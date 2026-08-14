"""Tests for delete_annotations_by_label service method."""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlmodel import Session

from lightly_studio.resolvers import annotation_label_resolver, annotation_resolver
from lightly_studio.services.annotations_service.delete_annotations_by_label import (
    delete_annotations_by_label,
)
from tests.helpers_resolvers import (
    create_annotation,
    create_annotation_label,
    create_collection,
    create_image,
)


def test_delete_annotations_by_label__success(db_session: Session) -> None:
    """Test the label's annotations on every image and the label itself are deleted."""
    dataset = create_collection(session=db_session)
    label_cat = create_annotation_label(
        session=db_session, root_collection_id=dataset.collection_id, label_name="cat"
    )
    label_dog = create_annotation_label(
        session=db_session, root_collection_id=dataset.collection_id, label_name="dog"
    )
    image_1 = create_image(session=db_session, collection_id=dataset.collection_id)
    image_2 = create_image(session=db_session, collection_id=dataset.collection_id)

    cat_ids = [
        create_annotation(
            session=db_session,
            collection_id=dataset.collection_id,
            sample_id=sample_id,
            annotation_label_id=label_cat.annotation_label_id,
        ).sample_id
        for sample_id in (image_1.sample_id, image_2.sample_id)
    ]
    dog_annotation = create_annotation(
        session=db_session,
        collection_id=dataset.collection_id,
        sample_id=image_1.sample_id,
        annotation_label_id=label_dog.annotation_label_id,
    )

    deleted_count = delete_annotations_by_label(
        session=db_session,
        annotation_label_id=label_cat.annotation_label_id,
    )

    assert deleted_count == 2
    for annotation_id in cat_ids:
        assert annotation_resolver.get_by_id(db_session, annotation_id) is None
    assert (
        annotation_label_resolver.get_by_id(
            session=db_session, label_id=label_cat.annotation_label_id
        )
        is None
    )
    # The other label with its annotation survives.
    assert annotation_resolver.get_by_id(db_session, dog_annotation.sample_id) is not None
    assert (
        annotation_label_resolver.get_by_id(
            session=db_session, label_id=label_dog.annotation_label_id
        )
        is not None
    )


def test_delete_annotations_by_label__raises_error_when_label_not_found(
    db_session: Session,
) -> None:
    """Test that a ValueError is raised for an unknown annotation label."""
    non_existent_label_id = uuid4()

    with pytest.raises(
        ValueError, match=f"Annotation label with id {non_existent_label_id} not found"
    ):
        delete_annotations_by_label(
            session=db_session,
            annotation_label_id=non_existent_label_id,
        )
