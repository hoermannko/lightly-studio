from __future__ import annotations

from uuid import uuid4

from fastapi.testclient import TestClient
from sqlmodel import Session

from lightly_studio.api.routes.api.status import (
    HTTP_STATUS_CONFLICT,
    HTTP_STATUS_CREATED,
    HTTP_STATUS_NOT_FOUND,
    HTTP_STATUS_OK,
)
from lightly_studio.resolvers import annotation_label_resolver, annotation_resolver
from tests.helpers_resolvers import (
    create_annotation,
    create_annotation_label,
    create_collection,
    create_image,
)


def test_create_annotation_label(db_session: Session, test_client: TestClient) -> None:
    collection = create_collection(session=db_session)
    collection_id = collection.collection_id
    dataset_id = collection.dataset_id
    input_label = {"annotation_label_name": "cat"}

    result = test_client.post(
        f"/api/collections/{collection_id!s}/annotation_labels",
        json=input_label,
    )
    assert result.status_code == HTTP_STATUS_CREATED
    assert result.json()["annotation_label_id"] is not None

    # Check that the label was created in the database
    all_labels = annotation_label_resolver.get_all(session=db_session, dataset_id=dataset_id)
    assert len(all_labels) == 1
    assert all_labels[0].annotation_label_name == "cat"


def test_get_annotation_labels(db_session: Session, test_client: TestClient) -> None:
    collection = create_collection(session=db_session)
    collection_id = collection.collection_id
    create_annotation_label(session=db_session, root_collection_id=collection_id, label_name="cat")

    labels_result = test_client.get(f"/api/collections/{collection_id!s}/annotation_labels")
    assert labels_result.status_code == HTTP_STATUS_OK

    assert len(labels_result.json()) == 1
    label = labels_result.json()[0]
    assert label["annotation_label_name"] == "cat"


def test_get_annotation_label(db_session: Session, test_client: TestClient) -> None:
    collection = create_collection(session=db_session)
    collection_id = collection.collection_id
    label_id = create_annotation_label(
        session=db_session, root_collection_id=collection_id, label_name="cat"
    ).annotation_label_id

    label_result = test_client.get(f"/api/annotation_labels/{label_id!s}")
    assert label_result.status_code == HTTP_STATUS_OK

    label = label_result.json()
    assert label["annotation_label_name"] == "cat"


def test_update_annotation_label(db_session: Session, test_client: TestClient) -> None:
    collection = create_collection(session=db_session)
    collection_id = collection.collection_id
    dataset_id = collection.dataset_id
    label_id = create_annotation_label(
        session=db_session, root_collection_id=collection_id, label_name="cat"
    ).annotation_label_id

    updated_label = {
        "annotation_label_name": "dog",
        "dataset_id": str(dataset_id),
    }

    label_result = test_client.put(
        f"/api/annotation_labels/{label_id!s}",
        json=updated_label,
    )
    assert label_result.status_code == HTTP_STATUS_OK

    label = label_result.json()
    assert label["annotation_label_name"] == "dog"


def test_update_annotation_label__duplicate_name(
    db_session: Session, test_client: TestClient
) -> None:
    collection = create_collection(session=db_session)
    collection_id = collection.collection_id
    dataset_id = collection.dataset_id
    create_annotation_label(session=db_session, root_collection_id=collection_id, label_name="cat")
    label_id = create_annotation_label(
        session=db_session, root_collection_id=collection_id, label_name="dog"
    ).annotation_label_id

    label_result = test_client.put(
        f"/api/annotation_labels/{label_id!s}",
        json={"annotation_label_name": "cat", "dataset_id": str(dataset_id)},
    )
    assert label_result.status_code == HTTP_STATUS_CONFLICT
    assert "already exists" in label_result.json()["detail"]

    # The label keeps its original name.
    label = annotation_label_resolver.get_by_id(session=db_session, label_id=label_id)
    assert label is not None
    assert label.annotation_label_name == "dog"


def test_update_annotation_label__same_name_is_allowed(
    db_session: Session, test_client: TestClient
) -> None:
    collection = create_collection(session=db_session)
    collection_id = collection.collection_id
    dataset_id = collection.dataset_id
    label_id = create_annotation_label(
        session=db_session, root_collection_id=collection_id, label_name="cat"
    ).annotation_label_id

    label_result = test_client.put(
        f"/api/annotation_labels/{label_id!s}",
        json={"annotation_label_name": "cat", "dataset_id": str(dataset_id)},
    )
    assert label_result.status_code == HTTP_STATUS_OK
    assert label_result.json()["annotation_label_name"] == "cat"


def test_update_annotation_label__with_annotations(
    db_session: Session, test_client: TestClient
) -> None:
    """Renaming a label carried by annotations repoints them all.

    Regression test: DuckDB rejects a plain UPDATE on a row referenced by a
    foreign key, so this only works with the create-repoint-delete strategy.
    """
    collection = create_collection(session=db_session)
    collection_id = collection.collection_id
    dataset_id = collection.dataset_id
    label = create_annotation_label(
        session=db_session, root_collection_id=collection_id, label_name="cat"
    )
    other_label = create_annotation_label(
        session=db_session, root_collection_id=collection_id, label_name="dog"
    )
    image = create_image(session=db_session, collection_id=collection_id)
    annotation_id = create_annotation(
        session=db_session,
        collection_id=collection_id,
        sample_id=image.sample_id,
        annotation_label_id=label.annotation_label_id,
    ).sample_id
    other_annotation_id = create_annotation(
        session=db_session,
        collection_id=collection_id,
        sample_id=image.sample_id,
        annotation_label_id=other_label.annotation_label_id,
    ).sample_id
    old_label_id = label.annotation_label_id

    label_result = test_client.put(
        f"/api/annotation_labels/{old_label_id!s}",
        json={"annotation_label_name": "kitten", "dataset_id": str(dataset_id)},
    )
    assert label_result.status_code == HTTP_STATUS_OK
    renamed = label_result.json()
    assert renamed["annotation_label_name"] == "kitten"

    db_session.expire_all()
    # The rename swaps the label row, so the old ID is gone.
    assert annotation_label_resolver.get_by_id(session=db_session, label_id=old_label_id) is None

    # All annotations of the renamed label now carry the new label.
    annotation = annotation_resolver.get_by_id(db_session, annotation_id)
    assert annotation is not None
    assert str(annotation.annotation_label_id) == renamed["annotation_label_id"]
    assert annotation.annotation_label.annotation_label_name == "kitten"

    # Annotations of other labels are untouched.
    other_annotation = annotation_resolver.get_by_id(db_session, other_annotation_id)
    assert other_annotation is not None
    assert other_annotation.annotation_label_id == other_label.annotation_label_id


def test_delete_annotation_label(db_session: Session, test_client: TestClient) -> None:
    collection_id = create_collection(session=db_session).collection_id
    label_id = create_annotation_label(
        session=db_session, root_collection_id=collection_id, label_name="cat"
    ).annotation_label_id

    label_result = test_client.delete(f"/api/annotation_labels/{label_id!s}")
    assert label_result.status_code == HTTP_STATUS_OK
    assert label_result.json() == {"deleted_annotations_count": 0}

    label_result = test_client.get(f"/api/annotation_labels/{label_id!s}")
    assert label_result.status_code == HTTP_STATUS_NOT_FOUND


def test_delete_annotation_label__deletes_annotations(
    db_session: Session, test_client: TestClient
) -> None:
    """Deleting a label also deletes every annotation carrying it."""
    collection = create_collection(session=db_session)
    collection_id = collection.collection_id
    label = create_annotation_label(
        session=db_session, root_collection_id=collection_id, label_name="cat"
    )
    other_label = create_annotation_label(
        session=db_session, root_collection_id=collection_id, label_name="dog"
    )
    image = create_image(session=db_session, collection_id=collection_id)
    annotation_id = create_annotation(
        session=db_session,
        collection_id=collection_id,
        sample_id=image.sample_id,
        annotation_label_id=label.annotation_label_id,
    ).sample_id
    kept_annotation_id = create_annotation(
        session=db_session,
        collection_id=collection_id,
        sample_id=image.sample_id,
        annotation_label_id=other_label.annotation_label_id,
    ).sample_id

    label_result = test_client.delete(f"/api/annotation_labels/{label.annotation_label_id!s}")
    assert label_result.status_code == HTTP_STATUS_OK
    assert label_result.json() == {"deleted_annotations_count": 1}

    db_session.expire_all()
    assert annotation_resolver.get_by_id(db_session, annotation_id) is None
    assert annotation_resolver.get_by_id(db_session, kept_annotation_id) is not None


def test_delete_annotation_label__not_found(test_client: TestClient) -> None:
    label_result = test_client.delete(f"/api/annotation_labels/{uuid4()!s}")
    assert label_result.status_code == HTTP_STATUS_NOT_FOUND
