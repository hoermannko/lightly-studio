"""Bulk-delete all annotations of one annotation collection across all parent samples."""

from __future__ import annotations

from uuid import UUID

from sqlmodel import Session, col, select

from lightly_studio.models.annotation.annotation_base import AnnotationBaseTable
from lightly_studio.models.sample import SampleTable
from lightly_studio.resolvers.annotation_resolver.delete_annotations_cascade import (
    delete_annotations_cascade,
)


def delete_all_by_collection_id(
    session: Session,
    annotation_collection_id: UUID,
) -> int:
    """Delete all annotations of one annotation collection, on every parent sample.

    Only the annotations (with their sample rows) are removed; the annotation
    collection row itself is kept and must be deleted separately, e.g. via
    ``collection_resolver.delete_annotation_collection``.

    Args:
        session: Database session.
        annotation_collection_id: Annotation collection whose annotations to delete.

    Returns:
        The number of deleted annotations.
    """
    # Select via the sample table rather than a join through annotation_base so stray
    # sample rows in the annotation collection (e.g. left behind by lean bulk deletes)
    # are removed too and cannot block deleting the collection row afterwards.
    annotation_ids = list(
        session.exec(
            select(col(SampleTable.sample_id)).where(
                col(SampleTable.collection_id) == annotation_collection_id
            )
        ).all()
    )
    parent_sample_ids = list(
        session.exec(
            select(col(AnnotationBaseTable.parent_sample_id))
            .join(
                SampleTable,
                col(SampleTable.sample_id) == col(AnnotationBaseTable.sample_id),
            )
            .where(col(SampleTable.collection_id) == annotation_collection_id)
            .distinct()
        ).all()
    )
    return delete_annotations_cascade(
        session=session,
        annotation_ids=annotation_ids,
        parent_sample_ids=parent_sample_ids,
    )
