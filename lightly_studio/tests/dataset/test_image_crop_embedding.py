from pathlib import Path
from uuid import uuid4

import numpy as np
import torch
from numpy.typing import NDArray
from PIL import Image

from lightly_studio.core.file_outcome_report import FileOutcome, FileOutcomeReport
from lightly_studio.dataset import image_crop_embedding
from lightly_studio.dataset.embedding_generator import ImageCrop
from lightly_studio.dataset.image_embedding import EmbeddingContext


def _width_context(embedding_dimension: int, max_batch_size: int) -> EmbeddingContext:
    return EmbeddingContext(
        embedding_dimension=embedding_dimension,
        max_batch_size=max_batch_size,
        device=torch.device("cpu"),
        preprocess=lambda image: torch.tensor([float(image.size[0])]),
        encode_batch=lambda images_tensor: images_tensor.numpy().astype(np.float32),
    )


def test_embed_image_crops_batched__empty_input_returns_empty_array() -> None:
    result = image_crop_embedding.embed_image_crops_batched(
        keyed_crops=[],
        context=_width_context(embedding_dimension=4, max_batch_size=2),
        show_progress=False,
        report=FileOutcomeReport(),
    )

    assert result.embeddings.shape == (0, 4)
    assert result.keys == []


def test_embed_image_crops_batched__preserves_input_order_across_filepaths(
    tmp_path: Path,
) -> None:
    image_a_path = tmp_path / "image_a.png"
    image_b_path = tmp_path / "image_b.png"
    Image.new("RGB", (100, 100), color=(255, 0, 0)).save(image_a_path)
    Image.new("RGB", (100, 100), color=(0, 255, 0)).save(image_b_path)

    # Crops are interleaved across two files, each with a distinct width. The
    # helper groups crops by filepath before encoding, so the encode order
    # (a, a, b, b) differs from the input order.
    key_0, key_1, key_2, key_3 = uuid4(), uuid4(), uuid4(), uuid4()
    keyed_crops = [
        (key_0, ImageCrop(filepath=str(image_a_path), x=0, y=0, width=5, height=10)),
        (key_1, ImageCrop(filepath=str(image_b_path), x=0, y=0, width=6, height=10)),
        (key_2, ImageCrop(filepath=str(image_a_path), x=0, y=0, width=7, height=10)),
        (key_3, ImageCrop(filepath=str(image_b_path), x=0, y=0, width=8, height=10)),
    ]
    encode_calls: list[int] = []

    def encode_batch(images_tensor: torch.Tensor) -> NDArray[np.float32]:
        encode_calls.append(images_tensor.size(0))
        # Each preprocessed crop is its width, so the batch is already the
        # expected (batch_size, 1) embedding; encode is the identity here.
        return images_tensor.numpy().astype(np.float32)

    result = image_crop_embedding.embed_image_crops_batched(
        keyed_crops=keyed_crops,
        context=EmbeddingContext(
            embedding_dimension=1,
            max_batch_size=3,
            device=torch.device("cpu"),
            preprocess=lambda image: torch.tensor([float(image.size[0])]),
            encode_batch=encode_batch,
        ),
        show_progress=False,
        report=FileOutcomeReport(),
    )

    # Encode order is [a:5, a:7, b:6, b:8]; with max_batch_size=3 the first
    # batch spans both files and the last crop forms a partial final batch.
    assert encode_calls == [3, 1]
    assert result.embeddings.shape == (4, 1)
    # keys follow the encode order, tagging each row with its sample id.
    assert result.keys == [key_0, key_2, key_1, key_3]
    assert result.embeddings[:, 0].tolist() == [5.0, 7.0, 6.0, 8.0]


def test_embed_image_crops_batched__skips_crops_from_broken_source_file(
    tmp_path: Path,
) -> None:
    good_path = tmp_path / "good.png"
    broken_path = tmp_path / "broken.png"
    Image.new("RGB", (100, 100), color=(255, 0, 0)).save(good_path)
    broken_path.write_bytes(b"not a valid image")

    # Two crops from a good file and two from a broken file, interleaved.
    good_0, broken_0, good_1, broken_1 = uuid4(), uuid4(), uuid4(), uuid4()
    keyed_crops = [
        (good_0, ImageCrop(filepath=str(good_path), x=0, y=0, width=5, height=10)),
        (broken_0, ImageCrop(filepath=str(broken_path), x=0, y=0, width=6, height=10)),
        (good_1, ImageCrop(filepath=str(good_path), x=0, y=0, width=7, height=10)),
        (broken_1, ImageCrop(filepath=str(broken_path), x=0, y=0, width=8, height=10)),
    ]

    report = FileOutcomeReport()
    result = image_crop_embedding.embed_image_crops_batched(
        keyed_crops=keyed_crops,
        context=_width_context(embedding_dimension=1, max_batch_size=8),
        show_progress=False,
        report=report,
    )

    # Only the crops from the good file are embedded, keyed by their sample id.
    assert result.keys == [good_0, good_1]
    assert result.embeddings[:, 0].tolist() == [5.0, 7.0]
    # The broken source file is recorded once, not once per crop.
    assert report._counts[FileOutcome.BROKEN] == 1
    assert report._counts[FileOutcome.ADDED] == 1
