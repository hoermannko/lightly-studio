"""Shared helper for batched image-crop embedding."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import numpy as np
import torch
from numpy.typing import NDArray
from tqdm import tqdm

from lightly_studio.core.file_outcome_report import FileOutcomeReport
from lightly_studio.dataset.embedding_generator import BatchedEmbeddingResult, ImageCrop
from lightly_studio.dataset.image_embedding import EmbeddingContext, open_image_as_rgb


@dataclass
class _KeptCropEmbeddings:
    """Accumulates encoded crop embeddings and their caller keys."""

    keys: list[UUID] = field(default_factory=list)
    batches: list[NDArray[np.float32]] = field(default_factory=list)


def embed_image_crops_batched(
    keyed_crops: Sequence[tuple[UUID, ImageCrop]],
    context: EmbeddingContext,
    show_progress: bool,
    report: FileOutcomeReport,
) -> BatchedEmbeddingResult:
    """Embed image crops, opening each source file once and preserving input order.

    Each source file's decode outcome is routed through ``report``: crops whose
    source file is broken are skipped and the file is recorded as broken once,
    the rest are embedded. Unexpected exceptions are not swallowed and propagate.
    Each embedding is returned tagged with the caller key paired with its crop.

    Args:
        keyed_crops: ``(key, crop)`` pairs to embed.
        context: Model-specific embedding configuration.
        show_progress: Whether to show a tqdm progress bar.
        report: Per-run outcome report; broken source files are recorded here.

    Returns:
        Embeddings for the successfully embedded crops, keyed by caller key.
    """
    total_crops = len(keyed_crops)
    if not total_crops:
        return BatchedEmbeddingResult(
            embeddings=np.empty((0, context.embedding_dimension), dtype=np.float32),
            keys=[],
        )

    if context.max_batch_size <= 0:
        raise ValueError("max_batch_size must be positive.")

    crops_by_filepath: dict[str, list[tuple[UUID, ImageCrop]]] = {}
    for key, image_crop in keyed_crops:
        crops_by_filepath.setdefault(image_crop.filepath, []).append((key, image_crop))

    # Reusable batch buffer, lazily sized from the first preprocessed crop.
    batch_buffer: torch.Tensor | None = None
    batch_keys: list[UUID] = []
    kept: _KeptCropEmbeddings = _KeptCropEmbeddings()

    with (
        tqdm(
            total=total_crops,
            desc="Generating crop embeddings",
            unit=" crops",
            disable=not show_progress,
        ) as progress_bar,
        torch.no_grad(),
    ):
        for filepath, keyed_group in crops_by_filepath.items():
            with report.track(filepath):
                image = open_image_as_rgb(filepath)
                for key, image_crop in keyed_group:
                    cropped = image.crop(
                        (
                            image_crop.x,
                            image_crop.y,
                            image_crop.x + image_crop.width,
                            image_crop.y + image_crop.height,
                        )
                    )
                    preprocessed = context.preprocess(cropped)
                    if batch_buffer is None:
                        batch_buffer = torch.empty(
                            (context.max_batch_size, *preprocessed.shape),
                            dtype=preprocessed.dtype,
                        )
                    batch_buffer[len(batch_keys)] = preprocessed
                    batch_keys.append(key)
                    if len(batch_keys) >= context.max_batch_size:
                        _flush_crop_batch(
                            batch_buffer=batch_buffer,
                            batch_keys=batch_keys,
                            kept=kept,
                            context=context,
                            progress_bar=progress_bar,
                        )

        _flush_crop_batch(
            batch_buffer=batch_buffer,
            batch_keys=batch_keys,
            kept=kept,
            context=context,
            progress_bar=progress_bar,
        )

    embeddings = (
        np.concatenate(kept.batches)
        if kept.batches
        else np.empty((0, context.embedding_dimension), dtype=np.float32)
    )
    return BatchedEmbeddingResult(embeddings=embeddings, keys=kept.keys)


def _flush_crop_batch(
    batch_buffer: torch.Tensor | None,
    batch_keys: list[UUID],
    kept: _KeptCropEmbeddings,
    context: EmbeddingContext,
    progress_bar: Any,
) -> None:
    """Encode the current crop batch, appending results to ``kept``."""
    if batch_buffer is None or not batch_keys:
        return
    filled = len(batch_keys)
    images_tensor = batch_buffer[:filled].to(context.device, non_blocking=True)
    batch_embeddings = context.encode_batch(images_tensor)
    kept.batches.append(np.asarray(batch_embeddings, dtype=np.float32))
    kept.keys.extend(batch_keys)
    progress_bar.update(filled)
    batch_keys.clear()
