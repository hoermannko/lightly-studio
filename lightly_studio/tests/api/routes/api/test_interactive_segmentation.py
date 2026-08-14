from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from lightly_studio.api.routes.api.status import (
    HTTP_STATUS_NOT_FOUND,
    HTTP_STATUS_OK,
    HTTP_STATUS_SERVICE_UNAVAILABLE,
    HTTP_STATUS_UNPROCESSABLE_ENTITY,
)
from lightly_studio.services import interactive_segmentation
from lightly_studio.services.interactive_segmentation import (
    EmptyMaskError,
    InteractiveSegmentationResult,
    InteractiveSegmentationUnavailableError,
)
from tests.helpers_resolvers import create_collection, create_image

_BODY = {"points": [{"x": 10.0, "y": 20.0, "positive": True}]}


def _url(collection_id: object, sample_id: object) -> str:
    return f"/api/collections/{collection_id!s}/samples/{sample_id!s}/interactive_segmentation"


def test_interactive_segmentation__success(
    db_session: Session, test_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    collection = create_collection(session=db_session)
    image = create_image(session=db_session, collection_id=collection.collection_id)

    captured: dict[str, object] = {}

    def _fake_segment(*, sample_id, image_path, points):  # type: ignore[no-untyped-def]
        captured["sample_id"] = sample_id
        captured["image_path"] = image_path
        captured["points"] = points
        return InteractiveSegmentationResult(
            segmentation_mask=[3, 4, 9], x=1, y=0, width=4, height=2, score=0.87
        )

    monkeypatch.setattr(interactive_segmentation, "segment", _fake_segment)

    response = test_client.post(
        _url(collection.collection_id, image.sample_id),
        json={
            "points": [
                {"x": 10.0, "y": 20.0, "positive": True},
                {"x": 30.0, "y": 40.0, "positive": False},
            ]
        },
    )

    assert response.status_code == HTTP_STATUS_OK
    assert response.json() == {
        "segmentation_mask": [3, 4, 9],
        "x": 1,
        "y": 0,
        "width": 4,
        "height": 2,
        "score": 0.87,
    }
    assert captured["sample_id"] == image.sample_id
    points = captured["points"]
    assert [(p.x, p.y, p.positive) for p in points] == [  # type: ignore[union-attr]
        (10.0, 20.0, True),
        (30.0, 40.0, False),
    ]


def test_interactive_segmentation__unknown_sample(
    db_session: Session, test_client: TestClient
) -> None:
    collection = create_collection(session=db_session)

    response = test_client.post(_url(collection.collection_id, uuid4()), json=_BODY)

    assert response.status_code == HTTP_STATUS_NOT_FOUND


def test_interactive_segmentation__dependencies_missing(
    db_session: Session, test_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    collection = create_collection(session=db_session)
    image = create_image(session=db_session, collection_id=collection.collection_id)

    def _raise_unavailable(**_kwargs: object) -> None:
        raise InteractiveSegmentationUnavailableError("transformers missing")

    monkeypatch.setattr(interactive_segmentation, "segment", _raise_unavailable)

    response = test_client.post(_url(collection.collection_id, image.sample_id), json=_BODY)

    assert response.status_code == HTTP_STATUS_SERVICE_UNAVAILABLE
    assert "transformers" in response.json()["detail"]


def test_interactive_segmentation__empty_mask(
    db_session: Session, test_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    collection = create_collection(session=db_session)
    image = create_image(session=db_session, collection_id=collection.collection_id)

    def _raise_empty(**_kwargs: object) -> None:
        raise EmptyMaskError("empty mask")

    monkeypatch.setattr(interactive_segmentation, "segment", _raise_empty)

    response = test_client.post(_url(collection.collection_id, image.sample_id), json=_BODY)

    assert response.status_code == HTTP_STATUS_UNPROCESSABLE_ENTITY


def test_interactive_segmentation__requires_points(
    db_session: Session, test_client: TestClient
) -> None:
    collection = create_collection(session=db_session)
    image = create_image(session=db_session, collection_id=collection.collection_id)

    response = test_client.post(
        _url(collection.collection_id, image.sample_id), json={"points": []}
    )

    assert response.status_code == HTTP_STATUS_UNPROCESSABLE_ENTITY
