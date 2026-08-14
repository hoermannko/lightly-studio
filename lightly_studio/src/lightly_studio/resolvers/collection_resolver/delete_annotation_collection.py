"""Delete an annotation collection row together with its collection-scoped dependents."""

from __future__ import annotations

from uuid import UUID

import sqlalchemy
from sqlmodel import Session, col, delete, select

from lightly_studio.models.annotation_collection_coverage import (
    AnnotationCollectionCoverageTable,
)
from lightly_studio.models.collection import CollectionTable
from lightly_studio.models.embedding_model import EmbeddingModelTable
from lightly_studio.models.evaluation_annotation_metric import (
    EvaluationAnnotationMetricTable,
)
from lightly_studio.models.evaluation_run import EvaluationRunTable
from lightly_studio.models.evaluation_sample_metric import EvaluationSampleMetricTable
from lightly_studio.models.sample import SampleTagLinkTable
from lightly_studio.models.tag import TagTable


def delete_annotation_collection(
    session: Session,
    annotation_collection_id: UUID,
) -> bool:
    """Delete an annotation collection and every row scoped to it.

    Expects the collection's annotations (and their sample rows) to be deleted
    beforehand, e.g. via ``annotation_resolver.delete_all_by_collection_id``.
    Removes evaluation runs comparing against this source (as ground truth or
    prediction) with their metrics, the collection's tags, embedding models and
    coverage rows, and finally the collection row itself.

    Args:
        session: Database session.
        annotation_collection_id: The annotation collection to delete.

    Returns:
        True if the collection was deleted, False if it was not found.
    """
    collection = session.get(CollectionTable, annotation_collection_id)
    if collection is None:
        return False

    references_collection = sqlalchemy.or_(
        col(EvaluationRunTable.gt_annotation_collection_id) == annotation_collection_id,
        col(EvaluationRunTable.pred_annotation_collection_id) == annotation_collection_id,
    )
    run_ids_subquery = select(col(EvaluationRunTable.id)).where(references_collection)
    session.exec(
        delete(EvaluationSampleMetricTable).where(
            col(EvaluationSampleMetricTable.evaluation_run_id).in_(run_ids_subquery)
        )
    )
    session.exec(
        delete(EvaluationAnnotationMetricTable).where(
            col(EvaluationAnnotationMetricTable.evaluation_run_id).in_(run_ids_subquery)
        )
    )
    # Commit before deleting the referenced runs: DuckDB reports false foreign key
    # violations when referencing rows are deleted in the same transaction.
    session.commit()
    session.exec(delete(EvaluationRunTable).where(references_collection))

    tag_ids_subquery = select(col(TagTable.tag_id)).where(
        col(TagTable.collection_id) == annotation_collection_id
    )
    session.exec(
        delete(SampleTagLinkTable).where(col(SampleTagLinkTable.tag_id).in_(tag_ids_subquery))
    )
    session.commit()
    session.exec(delete(TagTable).where(col(TagTable.collection_id) == annotation_collection_id))

    session.exec(
        delete(EmbeddingModelTable).where(
            col(EmbeddingModelTable.collection_id) == annotation_collection_id
        )
    )
    session.exec(
        delete(AnnotationCollectionCoverageTable).where(
            col(AnnotationCollectionCoverageTable.annotation_collection_id)
            == annotation_collection_id
        )
    )
    session.commit()

    session.delete(collection)
    session.commit()
    return True
