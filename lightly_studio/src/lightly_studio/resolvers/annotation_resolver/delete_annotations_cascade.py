"""Shared cascade for bulk-deleting annotations together with their sample rows."""

from __future__ import annotations

from uuid import UUID

from sqlmodel import Session, col, delete

from lightly_studio.models.annotation.annotation_base import AnnotationBaseTable
from lightly_studio.models.annotation.object_detection import (
    ObjectDetectionAnnotationTable,
)
from lightly_studio.models.annotation.segmentation import (
    SegmentationAnnotationTable,
)
from lightly_studio.models.metadata import SampleMetadataTable
from lightly_studio.models.sample import SampleTable, SampleTagLinkTable
from lightly_studio.models.sample_embedding import SampleEmbeddingTable
from lightly_studio.resolvers.annotation_resolver.delete_annotation import (
    delete_evaluation_metrics,
)
from lightly_studio.utils import batching


def delete_annotations_cascade(
    session: Session,
    annotation_ids: list[UUID],
    parent_sample_ids: list[UUID],
) -> int:
    """Delete the given annotations together with everything that references them.

    Removes the annotation detail rows, the annotation base rows, the annotations'
    own sample rows (tags, embeddings, metadata included) and invalidates
    evaluation metrics touching the annotations.

    Args:
        session: Database session.
        annotation_ids: Sample IDs of the annotations to delete.
        parent_sample_ids: Parent (image) sample IDs of those annotations; used to
            invalidate per-sample evaluation metrics.

    Returns:
        The number of deleted annotations.
    """
    if not annotation_ids:
        return 0

    # TODO(Jonas, 06/2026): Replace eager deletion with explicit evaluation invalidation once
    # evaluation results can be recomputed or marked stale independently from annotation updates.
    delete_evaluation_metrics(
        session=session,
        annotation_ids=annotation_ids,
        parent_sample_ids=parent_sample_ids,
    )
    for annotation_id_batch in batching.batched(items=annotation_ids):
        session.exec(
            delete(ObjectDetectionAnnotationTable).where(
                col(ObjectDetectionAnnotationTable.sample_id).in_(annotation_id_batch)
            )
        )
        session.exec(
            delete(SegmentationAnnotationTable).where(
                col(SegmentationAnnotationTable.sample_id).in_(annotation_id_batch)
            )
        )
    session.commit()

    # Delete the annotations using explicit DELETE to avoid relationship cascade issues
    for annotation_id_batch in batching.batched(items=annotation_ids):
        session.exec(
            delete(AnnotationBaseTable).where(
                col(AnnotationBaseTable.sample_id).in_(annotation_id_batch)
            )
        )
    session.commit()

    # Then delete the annotations' own sample rows (created specifically for the
    # annotations) together with everything that references them; the bulk DELETE
    # bypasses ORM relationship handling and there are no DB-level cascades.
    for annotation_id_batch in batching.batched(items=annotation_ids):
        session.exec(
            delete(SampleTagLinkTable).where(
                col(SampleTagLinkTable.sample_id).in_(annotation_id_batch)
            )
        )
        session.exec(
            delete(SampleEmbeddingTable).where(
                col(SampleEmbeddingTable.sample_id).in_(annotation_id_batch)
            )
        )
        session.exec(
            delete(SampleMetadataTable).where(
                col(SampleMetadataTable.sample_id).in_(annotation_id_batch)
            )
        )
    # Commit before deleting the sample rows: DuckDB reports false foreign key
    # violations when referencing rows are deleted in the same transaction.
    session.commit()

    for annotation_id_batch in batching.batched(items=annotation_ids):
        session.exec(delete(SampleTable).where(col(SampleTable.sample_id).in_(annotation_id_batch)))
    session.commit()

    return len(annotation_ids)
