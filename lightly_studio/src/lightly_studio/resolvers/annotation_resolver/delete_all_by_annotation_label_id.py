"""Bulk-delete all annotations carrying one annotation label across all parent samples."""

from __future__ import annotations

from uuid import UUID

from sqlmodel import Session, col, select

from lightly_studio.models.annotation.annotation_base import AnnotationBaseTable
from lightly_studio.resolvers.annotation_resolver.delete_annotations_cascade import (
    delete_annotations_cascade,
)


def delete_all_by_annotation_label_id(
    session: Session,
    annotation_label_id: UUID,
) -> int:
    """Delete all annotations with the given label, on every parent sample.

    Only the annotations (with their sample rows) are removed; the annotation
    label row itself is kept and must be deleted separately via
    ``annotation_label_resolver.delete``.

    Args:
        session: Database session.
        annotation_label_id: Label whose annotations to delete.

    Returns:
        The number of deleted annotations.
    """
    annotation_ids = list(
        session.exec(
            select(col(AnnotationBaseTable.sample_id)).where(
                col(AnnotationBaseTable.annotation_label_id) == annotation_label_id
            )
        ).all()
    )
    parent_sample_ids = list(
        session.exec(
            select(col(AnnotationBaseTable.parent_sample_id))
            .where(col(AnnotationBaseTable.annotation_label_id) == annotation_label_id)
            .distinct()
        ).all()
    )
    return delete_annotations_cascade(
        session=session,
        annotation_ids=annotation_ids,
        parent_sample_ids=parent_sample_ids,
    )
