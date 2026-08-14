"""Delete all annotations of one annotation source for a single sample."""

from __future__ import annotations

from uuid import UUID

from sqlmodel import Session

from lightly_studio.models.collection import SampleType
from lightly_studio.resolvers import annotation_resolver, collection_resolver


def delete_annotations_by_source_for_sample(
    session: Session,
    annotation_collection_id: UUID,
    parent_sample_id: UUID,
) -> int:
    """Delete all annotations of one annotation source for a single sample.

    The annotation collection itself is kept: it is shared across all samples,
    only its annotations on the given sample are removed.

    Args:
        session: Database session for executing the operation.
        annotation_collection_id: Annotation collection whose annotations to delete.
        parent_sample_id: The (image) sample whose annotations to delete.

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
    return annotation_resolver.delete_all_by_collection_id_and_parent_sample_id(
        session=session,
        annotation_collection_id=annotation_collection_id,
        parent_sample_id=parent_sample_id,
    )
