"""Delete an annotation source with all its annotations on every sample."""

from __future__ import annotations

from uuid import UUID

from sqlmodel import Session

from lightly_studio.models.collection import SampleType
from lightly_studio.resolvers import annotation_resolver, collection_resolver


def delete_annotations_by_source(
    session: Session,
    annotation_collection_id: UUID,
) -> int:
    """Delete an annotation source and all its annotations on every sample.

    Removes every annotation of the annotation collection across all parent
    samples and then deletes the annotation collection itself, so the source
    disappears entirely.

    Args:
        session: Database session for executing the operation.
        annotation_collection_id: The annotation source to delete.

    Returns:
        The number of deleted annotations.

    Raises:
        ValueError: If the annotation collection does not exist or is not an
            annotation collection.
    """
    collection_resolver.check_collection_type(
        session=session,
        collection_id=annotation_collection_id,
        expected_type=SampleType.ANNOTATION,
    )
    deleted_count = annotation_resolver.delete_all_by_collection_id(
        session=session,
        annotation_collection_id=annotation_collection_id,
    )
    collection_resolver.delete_annotation_collection(
        session=session,
        annotation_collection_id=annotation_collection_id,
    )
    return deleted_count
