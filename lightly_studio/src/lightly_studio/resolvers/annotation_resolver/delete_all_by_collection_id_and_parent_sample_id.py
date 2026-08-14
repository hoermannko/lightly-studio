"""Bulk-delete all annotations of one annotation collection for a single parent sample."""

from __future__ import annotations

from uuid import UUID

from sqlmodel import Session, col, select

from lightly_studio.models.annotation.annotation_base import AnnotationBaseTable
from lightly_studio.models.sample import SampleTable
from lightly_studio.resolvers.annotation_resolver.delete_annotations_cascade import (
    delete_annotations_cascade,
)


def delete_all_by_collection_id_and_parent_sample_id(
    session: Session,
    annotation_collection_id: UUID,
    parent_sample_id: UUID,
) -> int:
    """Delete all annotations of one annotation collection for a single parent sample.

    The annotation collection itself is kept: it is shared across all parent
    samples, only its annotations on the given parent sample are removed.

    Args:
        session: Database session.
        annotation_collection_id: Annotation collection whose annotations to delete.
        parent_sample_id: The (image) sample whose annotations to delete.

    Returns:
        The number of deleted annotations.
    """
    annotation_ids = list(
        session.exec(
            select(col(AnnotationBaseTable.sample_id))
            .join(
                SampleTable,
                col(SampleTable.sample_id) == col(AnnotationBaseTable.sample_id),
            )
            .where(col(AnnotationBaseTable.parent_sample_id) == parent_sample_id)
            .where(col(SampleTable.collection_id) == annotation_collection_id)
        ).all()
    )
    return delete_annotations_cascade(
        session=session,
        annotation_ids=annotation_ids,
        parent_sample_ids=[parent_sample_id],
    )
