from uuid import uuid4

from sqlmodel import Session, col, select

from lightly_studio.models.annotation.object_detection import (
    ObjectDetectionAnnotationTable,
)
from lightly_studio.models.metadata import SampleMetadataTable
from lightly_studio.models.sample import SampleTable, SampleTagLinkTable
from lightly_studio.models.sample_embedding import SampleEmbeddingTable
from lightly_studio.resolvers import annotation_resolver, collection_resolver
from tests.helpers_resolvers import (
    create_annotation,
    create_annotation_label,
    create_collection,
    create_embedding_model,
    create_image,
    create_sample_embedding,
    create_tag,
)


def test_delete_all_by_collection_id__deletes_source_on_all_samples(
    db_session: Session,
) -> None:
    """Test deleting one source's annotations on every image keeps other sources."""
    dataset = create_collection(session=db_session)
    label = create_annotation_label(session=db_session, root_collection_id=dataset.collection_id)
    image_1 = create_image(session=db_session, collection_id=dataset.collection_id)
    image_2 = create_image(session=db_session, collection_id=dataset.collection_id)

    source_a_ids = [
        create_annotation(
            session=db_session,
            collection_id=dataset.collection_id,
            sample_id=sample_id,
            annotation_label_id=label.annotation_label_id,
            annotation_collection_name="source_a",
        ).sample_id
        for sample_id in (image_1.sample_id, image_1.sample_id, image_2.sample_id)
    ]
    source_b_image_1 = create_annotation(
        session=db_session,
        collection_id=dataset.collection_id,
        sample_id=image_1.sample_id,
        annotation_label_id=label.annotation_label_id,
        annotation_collection_name="source_b",
    )
    source_a_collection_id = db_session.get(SampleTable, source_a_ids[0]).collection_id  # type: ignore[union-attr]

    deleted_count = annotation_resolver.delete_all_by_collection_id(
        session=db_session,
        annotation_collection_id=source_a_collection_id,
    )

    assert deleted_count == 3
    for annotation_id in source_a_ids:
        assert annotation_resolver.get_by_id(db_session, annotation_id) is None
        assert db_session.get(SampleTable, annotation_id) is None
    # The other source survives, and the emptied collection row is kept.
    assert annotation_resolver.get_by_id(db_session, source_b_image_1.sample_id) is not None
    assert (
        collection_resolver.get_by_id(session=db_session, collection_id=source_a_collection_id)
        is not None
    )


def test_delete_all_by_collection_id__deletes_related_rows(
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

    deleted_count = annotation_resolver.delete_all_by_collection_id(
        session=db_session,
        annotation_collection_id=annotation_collection_id,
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


def test_delete_all_by_collection_id__deletes_stray_sample_rows(
    db_session: Session,
) -> None:
    """Test sample rows without an annotation_base row are removed too."""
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

    stray_sample = SampleTable(collection_id=annotation_collection_id)
    db_session.add(stray_sample)
    db_session.commit()
    stray_sample_id = stray_sample.sample_id

    deleted_count = annotation_resolver.delete_all_by_collection_id(
        session=db_session,
        annotation_collection_id=annotation_collection_id,
    )

    assert deleted_count == 2
    assert db_session.get(SampleTable, stray_sample_id) is None


def test_delete_all_by_collection_id__returns_zero_when_no_match(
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

    deleted_count = annotation_resolver.delete_all_by_collection_id(
        session=db_session,
        annotation_collection_id=uuid4(),
    )

    assert deleted_count == 0
    assert annotation_resolver.get_by_id(db_session, annotation.sample_id) is not None
