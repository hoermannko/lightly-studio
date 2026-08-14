from uuid import uuid4

from sqlmodel import Session, col, select

from lightly_studio.models.annotation.object_detection import (
    ObjectDetectionAnnotationTable,
)
from lightly_studio.models.metadata import SampleMetadataTable
from lightly_studio.models.sample import SampleTable, SampleTagLinkTable
from lightly_studio.models.sample_embedding import SampleEmbeddingTable
from lightly_studio.resolvers import (
    annotation_resolver,
    evaluation_annotation_metric_resolver,
    evaluation_sample_metric_resolver,
)
from tests.helpers_resolvers import (
    create_annotation,
    create_annotation_label,
    create_collection,
    create_embedding_model,
    create_image,
    create_sample_embedding,
    create_tag,
)
from tests.resolvers.evaluation_sample_metric_resolver import (
    helpers as evaluation_sample_metric_helpers,
)
from tests.resolvers.evaluation_sample_metric_resolver.helpers import (
    AnnotationMetricStub,
    SampleMetricStub,
    TruePositiveMetricStub,
    create_annotation_metrics,
    create_sample_metrics,
)


def test_delete_all_by_collection_id_and_parent_sample_id__scopes_to_source_and_sample(
    db_session: Session,
) -> None:
    """Test deleting one source's annotations on one image keeps everything else."""
    dataset = create_collection(session=db_session)
    label = create_annotation_label(session=db_session, root_collection_id=dataset.collection_id)
    image_1 = create_image(session=db_session, collection_id=dataset.collection_id)
    image_2 = create_image(session=db_session, collection_id=dataset.collection_id)

    source_a_image_1_ids = [
        create_annotation(
            session=db_session,
            collection_id=dataset.collection_id,
            sample_id=image_1.sample_id,
            annotation_label_id=label.annotation_label_id,
            annotation_collection_name="source_a",
        ).sample_id
        for _ in range(2)
    ]
    source_a_image_2 = create_annotation(
        session=db_session,
        collection_id=dataset.collection_id,
        sample_id=image_2.sample_id,
        annotation_label_id=label.annotation_label_id,
        annotation_collection_name="source_a",
    )
    source_b_image_1 = create_annotation(
        session=db_session,
        collection_id=dataset.collection_id,
        sample_id=image_1.sample_id,
        annotation_label_id=label.annotation_label_id,
        annotation_collection_name="source_b",
    )
    source_a_collection_id = source_a_image_2.annotation_collection_id

    deleted_count = annotation_resolver.delete_all_by_collection_id_and_parent_sample_id(
        session=db_session,
        annotation_collection_id=source_a_collection_id,
        parent_sample_id=image_1.sample_id,
    )

    assert deleted_count == 2
    for annotation_id in source_a_image_1_ids:
        assert annotation_resolver.get_by_id(db_session, annotation_id) is None
        assert db_session.get(SampleTable, annotation_id) is None
    # Source A on the other image and source B on the same image survive.
    assert annotation_resolver.get_by_id(db_session, source_a_image_2.sample_id) is not None
    assert annotation_resolver.get_by_id(db_session, source_b_image_1.sample_id) is not None


def test_delete_all_by_collection_id_and_parent_sample_id__deletes_related_rows(
    db_session: Session,
) -> None:
    """Test deletion also removes detail, tag-link, embedding and metadata rows."""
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

    tag = create_tag(
        session=db_session,
        collection_id=annotation_collection_id,
        tag_name="annotation-tag",
        kind="annotation",
    )
    annotation.sample.tags.append(tag)
    db_session.add(annotation.sample)
    db_session.commit()

    embedding_model = create_embedding_model(
        session=db_session,
        collection_id=dataset.collection_id,
        embedding_dimension=3,
    )
    create_sample_embedding(
        session=db_session,
        sample_id=annotation_id,
        embedding_model_id=embedding_model.embedding_model_id,
        embedding=[0.1, 0.2, 0.3],
    )
    db_session.add(SampleMetadataTable(sample_id=annotation_id, data={"key": "value"}))
    db_session.commit()

    deleted_count = annotation_resolver.delete_all_by_collection_id_and_parent_sample_id(
        session=db_session,
        annotation_collection_id=annotation_collection_id,
        parent_sample_id=image.sample_id,
    )

    assert deleted_count == 1
    assert annotation_resolver.get_by_id(db_session, annotation_id) is None
    for table in (
        ObjectDetectionAnnotationTable,
        SampleTagLinkTable,
        SampleEmbeddingTable,
        SampleMetadataTable,
    ):
        rows = db_session.exec(select(table).where(col(table.sample_id) == annotation_id)).all()
        assert rows == [], f"Expected no {table.__tablename__} rows for the deleted annotation"
    assert db_session.get(SampleTable, annotation_id) is None


def test_delete_all_by_collection_id_and_parent_sample_id__returns_zero_when_no_match(
    db_session: Session,
) -> None:
    """Test that deleting with no matching annotations returns zero and changes nothing."""
    dataset = create_collection(session=db_session)
    label = create_annotation_label(session=db_session, root_collection_id=dataset.collection_id)
    image = create_image(session=db_session, collection_id=dataset.collection_id)
    annotation = create_annotation(
        session=db_session,
        collection_id=dataset.collection_id,
        sample_id=image.sample_id,
        annotation_label_id=label.annotation_label_id,
    )
    annotation_collection_id = annotation.annotation_collection_id

    deleted_count = annotation_resolver.delete_all_by_collection_id_and_parent_sample_id(
        session=db_session,
        annotation_collection_id=annotation_collection_id,
        parent_sample_id=uuid4(),
    )

    assert deleted_count == 0
    assert annotation_resolver.get_by_id(db_session, annotation.sample_id) is not None


def test_delete_all_by_collection_id_and_parent_sample_id__preserves_other_run_metrics(
    db_session: Session,
) -> None:
    """Test deletion only invalidates evaluation metrics for affected runs."""
    dataset = create_collection(session=db_session)
    run = evaluation_sample_metric_helpers.create_run(
        session=db_session,
        collection_id=dataset.collection_id,
        name="run1",
    )
    image = create_image(session=db_session, collection_id=dataset.collection_id)
    other_run = evaluation_sample_metric_helpers.create_run(
        session=db_session,
        collection_id=dataset.collection_id,
        name="run2",
    )

    label = create_annotation_label(
        session=db_session,
        root_collection_id=dataset.collection_id,
    )
    pred_annotation = create_annotation(
        session=db_session,
        collection_id=run.pred_annotation_collection_id,
        sample_id=image.sample_id,
        annotation_label_id=label.annotation_label_id,
    )
    gt_annotation = create_annotation(
        session=db_session,
        collection_id=run.gt_annotation_collection_id,
        sample_id=image.sample_id,
        annotation_label_id=label.annotation_label_id,
    )
    gt_annotation_collection_id = gt_annotation.annotation_collection_id

    create_annotation_metrics(
        session=db_session,
        run_id=run.id,
        annotation_metrics=[
            AnnotationMetricStub(
                sample_id=image.sample_id,
                metric_name="iou",
                value=0.75,
                pred_annotation_id=pred_annotation.sample_id,
                gt_annotation_id=gt_annotation.sample_id,
            )
        ],
    )
    create_sample_metrics(
        session=db_session,
        run_id=run.id,
        sample_metrics=[SampleMetricStub(sample_id=image.sample_id, metrics={"score": 0.5})],
    )
    create_annotation_metrics(
        session=db_session,
        run_id=other_run.id,
        true_positive_metric_stubs=[
            TruePositiveMetricStub(
                sample_id=image.sample_id,
                metric_name="iou",
                value=0.75,
                gt_annotation_label_id=label.annotation_label_id,
            )
        ],
    )
    create_sample_metrics(
        session=db_session,
        run_id=other_run.id,
        sample_metrics=[SampleMetricStub(sample_id=image.sample_id, metrics={"score": 0.5})],
    )

    deleted_count = annotation_resolver.delete_all_by_collection_id_and_parent_sample_id(
        session=db_session,
        annotation_collection_id=gt_annotation_collection_id,
        parent_sample_id=image.sample_id,
    )

    assert deleted_count == 1
    deleted_run_annotation_metrics = (
        evaluation_annotation_metric_resolver.get_all_by_evaluation_run_id(
            session=db_session,
            evaluation_run_id=run.id,
        )
    )
    deleted_run_sample_metrics = evaluation_sample_metric_resolver.get_all_by_evaluation_run_id(
        session=db_session,
        evaluation_run_id=run.id,
    )
    other_run_annotation_metrics = (
        evaluation_annotation_metric_resolver.get_all_by_evaluation_run_id(
            session=db_session,
            evaluation_run_id=other_run.id,
        )
    )
    other_run_sample_metrics = evaluation_sample_metric_resolver.get_all_by_evaluation_run_id(
        session=db_session,
        evaluation_run_id=other_run.id,
    )

    assert deleted_run_annotation_metrics == []
    assert deleted_run_sample_metrics == []
    assert len(other_run_annotation_metrics) == 1
    assert len(other_run_sample_metrics) == 1
