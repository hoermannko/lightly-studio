from pathlib import Path
from uuid import uuid4

import numpy as np
import pytest
import torch
from PIL import Image

from lightly_studio.core.file_outcome_report import FileOutcome, FileOutcomeReport
from lightly_studio.dataset import image_embedding
from lightly_studio.dataset.image_embedding import EmbeddingContext


def _width_context(embedding_dimension: int, max_batch_size: int) -> EmbeddingContext:
    # preprocess encodes an image as its width, so each embedding equals the
    # source image width and order/skip behaviour is easy to assert.
    return EmbeddingContext(
        embedding_dimension=embedding_dimension,
        max_batch_size=max_batch_size,
        device=torch.device("cpu"),
        preprocess=lambda image: torch.tensor([float(image.size[0])]),
        encode_batch=lambda images_tensor: images_tensor.numpy().astype(np.float32),
    )


def _write_image(path: Path, width: int) -> None:
    Image.new("RGB", (width, 10), color=(255, 0, 0)).save(path)


def test_embed_image_files_batched__empty_input_returns_empty_array() -> None:
    result = image_embedding.embed_image_files_batched(
        keyed_filepaths=[],
        context=_width_context(embedding_dimension=4, max_batch_size=2),
        show_progress=False,
        report=FileOutcomeReport(),
    )

    assert result.embeddings.shape == (0, 4)
    assert result.keys == []


def test_embed_image_files_batched__preserves_input_order(tmp_path: Path) -> None:
    # Each image has a distinct width, so the embeddings must come back in input
    # order across batches, each tagged with its sample id.
    widths = [5, 6, 7]
    keys = [uuid4() for _ in widths]
    keyed_filepaths = []
    for index, width in enumerate(widths):
        path = tmp_path / f"image_{index}.png"
        _write_image(path, width)
        keyed_filepaths.append((keys[index], str(path)))

    result = image_embedding.embed_image_files_batched(
        keyed_filepaths=keyed_filepaths,
        context=_width_context(embedding_dimension=1, max_batch_size=2),
        show_progress=False,
        report=FileOutcomeReport(),
    )

    assert result.embeddings.shape == (3, 1)
    assert result.keys == keys
    assert result.embeddings[:, 0].tolist() == [float(width) for width in widths]


def test_embed_image_files_batched__skips_broken_file_mid_batch(tmp_path: Path) -> None:
    # A broken file sits between two good ones inside a single batch. The good
    # ones are still embedded and the broken one is recorded, not fatal.
    good_first = tmp_path / "good_first.png"
    broken = tmp_path / "broken.png"
    good_last = tmp_path / "good_last.png"
    _write_image(good_first, width=5)
    broken.write_bytes(b"not a valid image")
    _write_image(good_last, width=7)
    key_first, key_broken, key_last = uuid4(), uuid4(), uuid4()

    report = FileOutcomeReport()
    result = image_embedding.embed_image_files_batched(
        keyed_filepaths=[
            (key_first, str(good_first)),
            (key_broken, str(broken)),
            (key_last, str(good_last)),
        ],
        context=_width_context(embedding_dimension=1, max_batch_size=8),
        show_progress=False,
        report=report,
    )

    # Only the good images come back, keyed by their sample id; the broken one
    # is skipped, never mapped to a wrong key by position.
    assert result.keys == [key_first, key_last]
    assert result.embeddings[:, 0].tolist() == [5.0, 7.0]
    assert report._counts[FileOutcome.BROKEN] == 1
    assert report._counts[FileOutcome.ADDED] == 2


def test_embed_image_files_batched__all_broken_returns_empty(tmp_path: Path) -> None:
    broken = tmp_path / "broken.png"
    broken.write_bytes(b"not a valid image")

    report = FileOutcomeReport()
    result = image_embedding.embed_image_files_batched(
        keyed_filepaths=[(uuid4(), str(broken))],
        context=_width_context(embedding_dimension=1, max_batch_size=8),
        show_progress=False,
        report=report,
    )

    assert result.keys == []
    assert result.embeddings.shape == (0, 1)
    assert report._counts[FileOutcome.BROKEN] == 1


def test_embed_image_files_batched__unexpected_error_propagates(tmp_path: Path) -> None:
    # A preprocess bug is not a broken input file and must not be swallowed.
    good = tmp_path / "good.png"
    _write_image(good, width=5)

    def failing_preprocess(_image: Image.Image) -> torch.Tensor:
        raise RuntimeError("preprocess bug")

    context = EmbeddingContext(
        embedding_dimension=1,
        max_batch_size=8,
        device=torch.device("cpu"),
        preprocess=failing_preprocess,
        encode_batch=lambda images_tensor: images_tensor.numpy().astype(np.float32),
    )

    with pytest.raises(RuntimeError, match="preprocess bug"):
        image_embedding.embed_image_files_batched(
            keyed_filepaths=[(uuid4(), str(good))],
            context=context,
            show_progress=False,
            report=FileOutcomeReport(),
        )
