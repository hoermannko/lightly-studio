"""Shared helpers for batched image embedding.

Holds the model-agnostic :class:`EmbeddingContext` used across the image and
image-crop embedding paths, plus the batched full-image embedding helper. The
crop-specific path lives in ``image_crop_embedding.py`` and reuses the same
``EmbeddingContext``.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from uuid import UUID

import fsspec
import numpy as np
import torch
from numpy.typing import NDArray
from PIL import Image, UnidentifiedImageError
from torch.utils.data import DataLoader, Dataset
from tqdm import tqdm

from lightly_studio.core.file_outcome_report import (
    BrokenInputFileError,
    FileOutcomeReport,
    InputFileError,
)
from lightly_studio.dataset.embedding_generator import BatchedEmbeddingResult


def open_image_as_rgb(filepath: str) -> Image.Image:
    """Open an image file and RGB-decode it, translating decode failures.

    This is the single decode boundary shared by the full-image and image-crop
    embedding paths: a present-but-undecodable file becomes a typed
    :class:`BrokenInputFileError`, which the callers route through
    :meth:`FileOutcomeReport.track`.

    Args:
        filepath: Path of the image file to open.

    Returns:
        The decoded RGB image.

    Raises:
        BrokenInputFileError: If the file is present but cannot be decoded.
    """
    try:
        with fsspec.open(filepath, "rb") as file:
            return Image.open(file).convert("RGB")
    except (OSError, UnidentifiedImageError) as exc:
        raise BrokenInputFileError(f"Could not decode image '{filepath}'.") from exc


@dataclass(frozen=True)
class EmbeddingContext:
    """Model-specific configuration for batched image and image-crop embedding.

    Attributes:
        embedding_dimension: Output embedding dimension.
        max_batch_size: Maximum images/crops encoded per model forward pass.
        device: Torch device for model inference.
        preprocess: Callable that converts a PIL image to a model input tensor.
        encode_batch: Callable that encodes a batch tensor and returns embeddings.
    """

    embedding_dimension: int
    max_batch_size: int
    device: torch.device
    preprocess: Callable[[Image.Image], torch.Tensor]
    encode_batch: Callable[[torch.Tensor], NDArray[np.float32]]


# One item as produced by ``_ImageFileDataset``: the input index paired with
# either its preprocessed tensor or the typed error explaining why it is broken.
_LoadedImage = tuple[int, "torch.Tensor | InputFileError"]


class _ImageFileDataset(Dataset[_LoadedImage]):
    """Dataset wrapping image file paths and a preprocess function.

    Used for efficient batched image loading and preprocessing.

    Because decoding runs inside the DataLoader (potentially in a worker
    process), a broken file cannot be recorded in the main-process report from
    here. Instead ``__getitem__`` *returns* the typed :class:`InputFileError`
    alongside the input index; the main-process collation in
    :func:`embed_image_files_batched` re-raises it inside
    :meth:`FileOutcomeReport.track` so the outcome is recorded there. This keeps
    a single broken image from aborting the whole batch.
    """

    def __init__(
        self,
        filepaths: list[str],
        preprocess: Callable[[Image.Image], torch.Tensor],
    ) -> None:
        self.filepaths = filepaths
        self.preprocess = preprocess

    def __len__(self) -> int:
        return len(self.filepaths)

    def __getitem__(self, idx: int) -> _LoadedImage:
        try:
            image = open_image_as_rgb(self.filepaths[idx])
        except BrokenInputFileError as error:
            return idx, error
        return idx, self.preprocess(image)


def _collate_loaded_images(batch: list[_LoadedImage]) -> list[_LoadedImage]:
    """Return the batch unchanged; broken items must not be tensor-collated."""
    return batch


def embed_image_files_batched(
    keyed_filepaths: Sequence[tuple[UUID, str]],
    context: EmbeddingContext,
    show_progress: bool,
    report: FileOutcomeReport,
) -> BatchedEmbeddingResult:
    """Embed image files in batches, skipping broken files and preserving order.

    Each file's decode outcome is routed through ``report``: broken files are
    recorded as broken and skipped, the rest are embedded. Unexpected exceptions
    (e.g. a preprocess or model bug) are not swallowed and propagate. Each
    embedding is returned tagged with the caller key paired with its filepath.

    Args:
        keyed_filepaths: ``(key, filepath)`` pairs to embed.
        context: Model-specific embedding configuration.
        show_progress: Whether to show a tqdm progress bar.
        report: Per-run outcome report; broken files are recorded here.

    Returns:
        Embeddings for the successfully embedded files, keyed by caller key.
    """
    total_images = len(keyed_filepaths)
    if not total_images:
        return BatchedEmbeddingResult(
            embeddings=np.empty((0, context.embedding_dimension), dtype=np.float32),
            keys=[],
        )

    if context.max_batch_size <= 0:
        raise ValueError("max_batch_size must be positive.")

    filepaths = [filepath for _, filepath in keyed_filepaths]
    dataset = _ImageFileDataset(filepaths, context.preprocess)

    # To avoid issues with db locking and multiprocessing we set the number of
    # workers to 0 (no multiprocessing). The DataLoader is still very useful for
    # batching and async prefetching of images.
    loader: DataLoader[_LoadedImage] = DataLoader(
        dataset,
        batch_size=context.max_batch_size,
        num_workers=0,  # must be 0 to avoid multiprocessing issues
        collate_fn=_collate_loaded_images,
    )

    kept_keys: list[UUID] = []
    kept_batches: list[NDArray[np.float32]] = []
    with (
        tqdm(
            total=total_images,
            desc="Generating embeddings",
            unit=" images",
            disable=not show_progress,
        ) as progress_bar,
        torch.no_grad(),
    ):
        for batch in loader:
            good_keys: list[UUID] = []
            good_tensors: list[torch.Tensor] = []
            for idx, item in batch:
                key, filepath = keyed_filepaths[idx]
                with report.track(filepath):
                    if isinstance(item, InputFileError):
                        raise item
                    good_keys.append(key)
                    good_tensors.append(item)
            if good_tensors:
                imgs = torch.stack(good_tensors).to(context.device, non_blocking=True)
                kept_batches.append(np.asarray(context.encode_batch(imgs), dtype=np.float32))
                kept_keys.extend(good_keys)
            progress_bar.update(len(batch))

    embeddings = (
        np.concatenate(kept_batches)
        if kept_batches
        else np.empty((0, context.embedding_dimension), dtype=np.float32)
    )
    return BatchedEmbeddingResult(embeddings=embeddings, keys=kept_keys)
