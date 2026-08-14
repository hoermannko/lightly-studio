"""Delete an annotation label with all its annotations on every sample."""

from __future__ import annotations

from uuid import UUID

from sqlmodel import Session

from lightly_studio.resolvers import annotation_label_resolver, annotation_resolver


def delete_annotations_by_label(
    session: Session,
    annotation_label_id: UUID,
) -> int:
    """Delete an annotation label and all annotations carrying it.

    Removes every annotation with the given label across all parent samples and
    then deletes the label itself, so the class disappears entirely.

    Args:
        session: Database session for executing the operation.
        annotation_label_id: The annotation label to delete.

    Returns:
        The number of deleted annotations.

    Raises:
        ValueError: If the annotation label does not exist.
    """
    label = annotation_label_resolver.get_by_id(session=session, label_id=annotation_label_id)
    if label is None:
        raise ValueError(f"Annotation label with id {annotation_label_id} not found")

    deleted_count = annotation_resolver.delete_all_by_annotation_label_id(
        session=session,
        annotation_label_id=annotation_label_id,
    )
    annotation_label_resolver.delete(session=session, label_id=annotation_label_id)
    return deleted_count
