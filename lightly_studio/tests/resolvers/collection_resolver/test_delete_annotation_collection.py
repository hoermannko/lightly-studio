from uuid import uuid4

from sqlmodel import Session, col, select

from lightly_studio.models.annotation_collection_coverage import (
    AnnotationCollectionCoverageTable,
)
from lightly_studio.models.collection import SampleType
from lightly_studio.models.embedding_model import EmbeddingModelTable
from lightly_studio.models.evaluation_run import EvaluationRunTable
from lightly_studio.models.tag import TagTable
from lightly_studio.resolvers import (
    annotation_collection_coverage_resolver,
    collection_resolver,
    evaluation_annotation_metric_resolver,
    evaluation_sample_metric_resolver,
)
from tests.helpers_resolvers import (
    create_collection,
    create_embedding_model,
    create_image,
    create_tag,
)
from tests.resolvers.evaluation_sample_metric_resolver import (
    helpers as evaluation_sample_metric_helpers,
)
from tests.resolvers.evaluation_sample_metric_resolver.helpers import (
    AnnotationMetricStub,
    SampleMetricStub,
    create_annotation_metrics,
    create_sample_metrics,
)


def test_delete_annotation_collection__deletes_scoped_rows(db_session: Session) -> None:
    """Test the collection row, its tags, embedding models and coverage rows are removed."""
    dataset = create_collection(session=db_session)
    image = create_image(session=db_session, collection_id=dataset.collection_id)
    annotation_collection = create_collection(
        session=db_session,
        collection_name="source_a",
        parent_collection_id=dataset.collection_id,
        sample_type=SampleType.ANNOTATION,
    )
    annotation_collection_id = annotation_collection.collection_id

    create_tag(
        session=db_session,
        collection_id=annotation_collection_id,
        tag_name="annotation-tag",
        kind="annotation",
    )
    create_embedding_model(
        session=db_session,
        collection_id=annotation_collection_id,
        embedding_dimension=3,
    )
    annotation_collection_coverage_resolver.add_many(
        session=db_session,
        annotation_collection_id=annotation_collection_id,
        parent_sample_ids=[image.sample_id],
    )
    db_session.commit()

    deleted = collection_resolver.delete_annotation_collection(
        session=db_session,
        annotation_collection_id=annotation_collection_id,
    )

    assert deleted is True
    assert (
        collection_resolver.get_by_id(session=db_session, collection_id=annotation_collection_id)
        is None
    )
    tags = db_session.exec(
        select(TagTable).where(col(TagTable.collection_id) == annotation_collection_id)
    ).all()
    assert tags == []
    embedding_models = db_session.exec(
        select(EmbeddingModelTable).where(
            col(EmbeddingModelTable.collection_id) == annotation_collection_id
        )
    ).all()
    assert embedding_models == []
    coverage_rows = db_session.exec(
        select(AnnotationCollectionCoverageTable).where(
            col(AnnotationCollectionCoverageTable.annotation_collection_id)
            == annotation_collection_id
        )
    ).all()
    assert coverage_rows == []
    # The parent dataset collection is untouched.
    assert (
        collection_resolver.get_by_id(session=db_session, collection_id=dataset.collection_id)
        is not None
    )


def test_delete_annotation_collection__deletes_referencing_evaluation_runs(
    db_session: Session,
) -> None:
    """Test evaluation runs comparing against the source are removed with their metrics."""
    dataset = create_collection(session=db_session)
    image = create_image(session=db_session, collection_id=dataset.collection_id)
    run = evaluation_sample_metric_helpers.create_run(
        session=db_session,
        collection_id=dataset.collection_id,
        name="run1",
    )
    other_run = evaluation_sample_metric_helpers.create_run(
        session=db_session,
        collection_id=dataset.collection_id,
        name="run2",
    )
    run_id = run.id
    other_run_id = other_run.id
    gt_annotation_collection_id = run.gt_annotation_collection_id
    for metric_run_id in (run_id, other_run_id):
        create_annotation_metrics(
            session=db_session,
            run_id=metric_run_id,
            annotation_metrics=[
                AnnotationMetricStub(sample_id=image.sample_id, metric_name="iou", value=0.75)
            ],
        )
        create_sample_metrics(
            session=db_session,
            run_id=metric_run_id,
            sample_metrics=[SampleMetricStub(sample_id=image.sample_id, metrics={"score": 0.5})],
        )

    deleted = collection_resolver.delete_annotation_collection(
        session=db_session,
        annotation_collection_id=gt_annotation_collection_id,
    )

    assert deleted is True
    assert db_session.get(EvaluationRunTable, run_id) is None
    assert (
        evaluation_annotation_metric_resolver.get_all_by_evaluation_run_id(
            session=db_session, evaluation_run_id=run_id
        )
        == []
    )
    assert (
        evaluation_sample_metric_resolver.get_all_by_evaluation_run_id(
            session=db_session, evaluation_run_id=run_id
        )
        == []
    )
    # A run against other sources keeps its metrics.
    assert db_session.get(EvaluationRunTable, other_run_id) is not None
    assert (
        len(
            evaluation_annotation_metric_resolver.get_all_by_evaluation_run_id(
                session=db_session, evaluation_run_id=other_run_id
            )
        )
        == 1
    )
    assert (
        len(
            evaluation_sample_metric_resolver.get_all_by_evaluation_run_id(
                session=db_session, evaluation_run_id=other_run_id
            )
        )
        == 1
    )


def test_delete_annotation_collection__returns_false_when_not_found(
    db_session: Session,
) -> None:
    """Test that an unknown collection id is reported as not found."""
    deleted = collection_resolver.delete_annotation_collection(
        session=db_session,
        annotation_collection_id=uuid4(),
    )
    assert deleted is False
