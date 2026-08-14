"""Tests for delete_annotations_by_source_for_sample service method."""

from __future__ import annotations

from uuid import uuid4

import pytest
from sqlmodel import Session

from lightly_studio.resolvers import annotation_resolver
from lightly_studio.services.annotations_service.delete_annotations_by_source_for_sample import (
    delete_annotations_by_source_for_sample,
)
from tests.helpers_resolvers import (
    create_annotation,
    create_annotation_label,
    create_collection,
    create_image,
)


def test_delete_annotations_by_source_for_sample__success(
    db_session: Session,
) -> None:
    """Test successful deletion of one source's annotations on one sample."""
    dataset = create_collection(session=db_session)
    label = create_annotation_label(session=db_session, root_collection_id=dataset.collection_id)
    image = create_image(session=db_session, collection_id=dataset.collection_id)
    annotation = create_annotation(
        session=db_session,
        collection_id=dataset.collection_id,
        sample_id=image.sample_id,
        annotation_label_id=label.annotation_label_id,
    )
    annotation_id = annotation.sample_id
    annotation_collection_id = annotation.annotation_collection_id

    deleted_count = delete_annotations_by_source_for_sample(
        session=db_session,
        annotation_collection_id=annotation_collection_id,
        parent_sample_id=image.sample_id,
    )

    assert deleted_count == 1
    assert annotation_resolver.get_by_id(db_session, annotation_id) is None


def test_delete_annotations_by_source_for_sample__raises_error_when_collection_not_found(
    db_session: Session,
) -> None:
    """Test that a ValueError is raised for an unknown annotation collection."""
    non_existent_collection_id = uuid4()

    with pytest.raises(
        ValueError, match=f"Collection with id {non_existent_collection_id} not found"
    ):
        delete_annotations_by_source_for_sample(
            session=db_session,
            annotation_collection_id=non_existent_collection_id,
            parent_sample_id=uuid4(),
        )


def test_delete_annotations_by_source_for_sample__raises_error_for_non_annotation_collection(
    db_session: Session,
) -> None:
    """Test that a ValueError is raised when the collection is not an annotation collection."""
    dataset = create_collection(session=db_session)

    with pytest.raises(ValueError, match="expected 'annotation'"):
        delete_annotations_by_source_for_sample(
            session=db_session,
            annotation_collection_id=dataset.collection_id,
            parent_sample_id=uuid4(),
        )
