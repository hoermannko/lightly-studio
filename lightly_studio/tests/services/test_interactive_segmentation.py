from __future__ import annotations

import numpy as np
import pytest

from lightly_studio.services.interactive_segmentation import (
    EmptyMaskError,
    mask_to_rle_and_bbox,
)


def _decode_rle(rle: list[int], size: int) -> np.ndarray:
    """Reference decoder matching the frontend's decodeRLEToBinaryMask."""
    mask = np.zeros(size, dtype=np.uint8)
    index = 0
    value = 0
    for count in rle:
        mask[index : index + count] = value
        index += count
        value = 1 - value
    return mask


def test_mask_to_rle_and_bbox__roundtrip() -> None:
    mask = np.zeros((10, 8), dtype=np.uint8)
    mask[2:5, 3:7] = 1

    rle, (x, y, width, height) = mask_to_rle_and_bbox(mask)

    assert (x, y, width, height) == (3, 2, 4, 3)
    assert sum(rle) == mask.size
    decoded = _decode_rle(rle, mask.size).reshape(mask.shape)
    np.testing.assert_array_equal(decoded, mask)


def test_mask_to_rle_and_bbox__mask_touching_origin_starts_with_zero_run() -> None:
    """A mask covering pixel (0, 0) must start the RLE with an empty 0-run."""
    mask = np.zeros((4, 4), dtype=np.uint8)
    mask[0:2, 0:2] = 1

    rle, (x, y, width, height) = mask_to_rle_and_bbox(mask)

    assert (x, y, width, height) == (0, 0, 2, 2)
    decoded = _decode_rle(rle, mask.size).reshape(mask.shape)
    np.testing.assert_array_equal(decoded, mask)


def test_mask_to_rle_and_bbox__empty_mask_raises() -> None:
    with pytest.raises(EmptyMaskError):
        mask_to_rle_and_bbox(np.zeros((4, 4), dtype=np.uint8))
