"""Tests for delete_annotations_by_source service method."""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlmodel import Session

from lightly_studio.resolvers import annotation_resolver, collection_resolver
from lightly_studio.services.annotations_service.delete_annotations_by_source import (
    delete_annotations_by_source,
)
from tests.helpers_resolvers import (
    create_annotation,
    create_annotation_label,
    create_collection,
    create_image,
)


def test_delete_annotations_by_source__success(db_session: Session) -> None:
    """Test the source's annotations on every image and the source itself are deleted."""
    dataset = create_collection(session=db_session)
    label = create_annotation_label(session=db_session, root_collection_id=dataset.collection_id)
    image_1 = create_image(session=db_session, collection_id=dataset.collection_id)
    image_2 = create_image(session=db_session, collection_id=dataset.collection_id)

    source_a_ids = [
        create_annotation(
            session=db_session,
            collection_id=dataset.collection_id,
            sample_id=sample_id,
            annotation_label_id=label.annotation_label_id,
            annotation_collection_name="source_a",
        ).sample_id
        for sample_id in (image_1.sample_id, image_2.sample_id)
    ]
    source_b_annotation = create_annotation(
        session=db_session,
        collection_id=dataset.collection_id,
        sample_id=image_1.sample_id,
        annotation_label_id=label.annotation_label_id,
        annotation_collection_name="source_b",
    )
    source_a_collection_id = annotation_resolver.get_by_id(
        db_session, source_a_ids[0]
    ).annotation_collection_id  # type: ignore[union-attr]
    source_b_collection_id = source_b_annotation.annotation_collection_id

    deleted_count = delete_annotations_by_source(
        session=db_session,
        annotation_collection_id=source_a_collection_id,
    )

    assert deleted_count == 2
    for annotation_id in source_a_ids:
        assert annotation_resolver.get_by_id(db_session, annotation_id) is None
    assert (
        collection_resolver.get_by_id(session=db_session, collection_id=source_a_collection_id)
        is None
    )
    # The other source with its annotations survives.
    assert annotation_resolver.get_by_id(db_session, source_b_annotation.sample_id) is not None
    assert (
        collection_resolver.get_by_id(session=db_session, collection_id=source_b_collection_id)
        is not None
    )


def test_delete_annotations_by_source__raises_error_when_collection_not_found(
    db_session: Session,
) -> None:
    """Test that a ValueError is raised for an unknown annotation collection."""
    non_existent_collection_id = uuid4()

    with pytest.raises(
        ValueError, match=f"Collection with id {non_existent_collection_id} not found"
    ):
        delete_annotations_by_source(
            session=db_session,
            annotation_collection_id=non_existent_collection_id,
        )


def test_delete_annotations_by_source__raises_error_for_non_annotation_collection(
    db_session: Session,
) -> None:
    """Test that a ValueError is raised when the collection is not an annotation collection."""
    dataset = create_collection(session=db_session)

    with pytest.raises(ValueError, match="annotation"):
        delete_annotations_by_source(
            session=db_session,
            annotation_collection_id=dataset.collection_id,
        )
