"""Interactive point-prompt segmentation backed by SAM3's tracker head.

The service is optional at runtime: ``transformers`` is not a lightly_studio
dependency, so the model classes are imported lazily and a missing install
surfaces as :class:`InteractiveSegmentationUnavailableError` (the API maps it
to 503). The heavyweight part of a request is the image encoder; its output is
cached per sample so refining a mask with more points only re-runs the mask
decoder (~ms instead of seconds).
"""

from __future__ import annotations

import logging
import os
import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any
from uuid import UUID

import numpy as np
import PIL.Image
import torch
from labelformat.model.binary_mask_segmentation import BinaryMaskSegmentation
from labelformat.model.bounding_box import BoundingBox
from numpy.typing import NDArray

logger = logging.getLogger(__name__)

DEFAULT_MODEL_ID = "facebook/sam3"
_MODEL_ID_ENV = "LIGHTLY_STUDIO_SAM_MODEL"
_DEVICE_ENV = "LIGHTLY_STUDIO_SAM_DEVICE"
# Image-encoder outputs are ~tens of MB per sample; keep only a few.
_EMBEDDINGS_CACHE_SIZE = 4


class InteractiveSegmentationUnavailableError(RuntimeError):
    """Raised when the SAM dependencies are not installed in this environment."""


class EmptyMaskError(RuntimeError):
    """Raised when the model produces an empty mask for the given points."""


@dataclass
class PointPrompt:
    """A single point prompt in image pixel coordinates."""

    x: float
    y: float
    positive: bool


@dataclass
class InteractiveSegmentationResult:
    """Mask produced for a set of point prompts."""

    segmentation_mask: list[int]
    x: int
    y: int
    width: int
    height: int
    score: float


def mask_to_rle_and_bbox(
    mask: NDArray[np.uint8],
) -> tuple[list[int], tuple[int, int, int, int]]:
    """Convert a full-image binary mask to the annotation RLE + bbox format.

    Uses the same labelformat encoding as the SAM3 batch plugin so the masks
    round-trip through the existing segmentation rendering and editing paths.
    """
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        raise EmptyMaskError("The model produced an empty mask for these points.")

    x_min = int(xs.min())
    y_min = int(ys.min())
    width = int(xs.max()) - x_min + 1
    height = int(ys.max()) - y_min + 1
    bounding_box = BoundingBox(
        xmin=float(x_min),
        ymin=float(y_min),
        xmax=float(x_min + width),
        ymax=float(y_min + height),
    )
    segmentation = BinaryMaskSegmentation.from_binary_mask(mask.astype(np.int_), bounding_box)
    return segmentation.get_rle(), (x_min, y_min, width, height)


class _SamPointSegmenter:
    """Lazy singleton around Sam3TrackerModel with a per-sample embedding cache."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._model: Any = None
        self._processor: Any = None
        self._device = ""
        self._model_id = ""
        self._embeddings: OrderedDict[UUID, Any] = OrderedDict()

    def _resolve_device(self) -> str:
        configured = os.environ.get(_DEVICE_ENV)
        if configured:
            return configured
        return "cuda" if torch.cuda.is_available() else "cpu"

    def _load(self, model_id: str, device: str) -> None:
        if self._model is not None and self._model_id == model_id and self._device == device:
            return

        try:
            # Lazy: transformers is an optional dependency of the server environment.
            from transformers import (  # type: ignore[import-not-found]  # noqa: PLC0415
                Sam3TrackerModel,
                Sam3TrackerProcessor,
            )
        except ImportError as exc:
            raise InteractiveSegmentationUnavailableError(
                "Interactive segmentation requires the `transformers` package with "
                "SAM3 support in the LightlyStudio server environment."
            ) from exc

        logger.info("Loading SAM tracker model (%s) on device: %s", model_id, device)
        # bf16 at load time on CUDA halves the VRAM footprint; loading fp32 and
        # converting afterwards would spike ~3.4GB first (see the SAM3 plugin).
        dtype = torch.bfloat16 if device == "cuda" else None
        self._model = Sam3TrackerModel.from_pretrained(model_id, dtype=dtype).to(device).eval()
        self._processor = Sam3TrackerProcessor.from_pretrained(model_id)
        self._device = device
        self._model_id = model_id
        self._embeddings.clear()

    def _image_embeddings(self, sample_id: UUID, pixel_values: Any) -> Any:
        cached = self._embeddings.get(sample_id)
        if cached is not None:
            self._embeddings.move_to_end(sample_id)
            return cached

        with torch.no_grad():
            embeddings = self._model.get_image_embeddings(pixel_values)
        self._embeddings[sample_id] = embeddings
        while len(self._embeddings) > _EMBEDDINGS_CACHE_SIZE:
            self._embeddings.popitem(last=False)
        return embeddings

    def segment(
        self, *, sample_id: UUID, image_path: str, points: list[PointPrompt]
    ) -> InteractiveSegmentationResult:
        """Run point-prompted segmentation and return the best mask."""
        with self._lock:
            self._load(os.environ.get(_MODEL_ID_ENV, DEFAULT_MODEL_ID), self._resolve_device())
            try:
                with PIL.Image.open(image_path) as opened_image:
                    image = opened_image.convert("RGB")

                input_points = [[[[point.x, point.y] for point in points]]]
                input_labels = [[[1 if point.positive else 0 for point in points]]]
                inputs = self._processor(
                    images=image,
                    input_points=input_points,
                    input_labels=input_labels,
                    return_tensors="pt",
                )
                model_dtype = next(self._model.parameters()).dtype
                inputs = {
                    key: (
                        value.to(device=self._device, dtype=model_dtype)
                        if torch.is_floating_point(value)
                        else value.to(self._device)
                    )
                    for key, value in inputs.items()
                }

                embeddings = self._image_embeddings(sample_id, inputs["pixel_values"])
                with torch.no_grad():
                    outputs = self._model(
                        image_embeddings=embeddings,
                        input_points=inputs["input_points"],
                        input_labels=inputs["input_labels"],
                        multimask_output=True,
                    )

                # Post-process on CPU fp32: numpy has no bfloat16 and the
                # full-resolution upsampling is cheap for a single mask set.
                masks = self._processor.post_process_masks(
                    outputs.pred_masks.detach().float().cpu(),
                    inputs["original_sizes"].cpu(),
                )[0]
                iou_scores = outputs.iou_scores.detach().float().cpu().reshape(-1)
                best = int(iou_scores.argmax())
                score = float(iou_scores[best].clamp(0.0, 1.0))
                mask: NDArray[np.uint8] = masks[0, best].numpy().astype(np.uint8)
                del outputs, masks

                rle, (x, y, width, height) = mask_to_rle_and_bbox(mask)
                return InteractiveSegmentationResult(
                    segmentation_mask=rle,
                    x=x,
                    y=y,
                    width=width,
                    height=height,
                    score=score,
                )
            except (InteractiveSegmentationUnavailableError, EmptyMaskError):
                raise
            except Exception:
                if self._device == "cuda":
                    # Release cached allocator blocks so a failed (e.g. OOM'd)
                    # request doesn't pin VRAM for the server's lifetime.
                    torch.cuda.empty_cache()
                raise


_segmenter = _SamPointSegmenter()


def segment(
    *, sample_id: UUID, image_path: str, points: list[PointPrompt]
) -> InteractiveSegmentationResult:
    """Module-level entry point (kept patchable for tests)."""
    return _segmenter.segment(sample_id=sample_id, image_path=image_path, points=points)
