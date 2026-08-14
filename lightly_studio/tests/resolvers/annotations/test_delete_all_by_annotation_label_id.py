from uuid import uuid4

from sqlmodel import Session

from lightly_studio.models.sample import SampleTable
from lightly_studio.resolvers import annotation_label_resolver, annotation_resolver
from tests.helpers_resolvers import (
    create_annotation,
    create_annotation_label,
    create_collection,
    create_image,
)


def test_delete_all_by_annotation_label_id__deletes_label_on_all_samples_and_sources(
    db_session: Session,
) -> None:
    """Test deleting one label's annotations across images and sources keeps other labels."""
    dataset = create_collection(session=db_session)
    label_cat = create_annotation_label(
        session=db_session, root_collection_id=dataset.collection_id, label_name="cat"
    )
    label_dog = create_annotation_label(
        session=db_session, root_collection_id=dataset.collection_id, label_name="dog"
    )
    image_1 = create_image(session=db_session, collection_id=dataset.collection_id)
    image_2 = create_image(session=db_session, collection_id=dataset.collection_id)

    cat_ids = [
        create_annotation(
            session=db_session,
            collection_id=dataset.collection_id,
            sample_id=sample_id,
            annotation_label_id=label_cat.annotation_label_id,
            annotation_collection_name=source,
        ).sample_id
        for sample_id, source in (
            (image_1.sample_id, "source_a"),
            (image_2.sample_id, "source_a"),
            (image_1.sample_id, "source_b"),
        )
    ]
    dog_annotation = create_annotation(
        session=db_session,
        collection_id=dataset.collection_id,
        sample_id=image_1.sample_id,
        annotation_label_id=label_dog.annotation_label_id,
        annotation_collection_name="source_a",
    )

    deleted_count = annotation_resolver.delete_all_by_annotation_label_id(
        session=db_session,
        annotation_label_id=label_cat.annotation_label_id,
    )

    assert deleted_count == 3
    for annotation_id in cat_ids:
        assert annotation_resolver.get_by_id(db_session, annotation_id) is None
        assert db_session.get(SampleTable, annotation_id) is None
    # The other label's annotation survives, and the label row itself is kept.
    assert annotation_resolver.get_by_id(db_session, dog_annotation.sample_id) is not None
    assert (
        annotation_label_resolver.get_by_id(
            session=db_session, label_id=label_cat.annotation_label_id
        )
        is not None
    )


def test_delete_all_by_annotation_label_id__returns_zero_when_no_match(
    db_session: Session,
) -> None:
    """Test that deleting an unused label id returns zero and changes nothing."""
    dataset = create_collection(session=db_session)
    label = create_annotation_label(session=db_session, root_collection_id=dataset.collection_id)
    image = create_image(session=db_session, collection_id=dataset.collection_id)
    annotation = create_annotation(
        session=db_session,
        collection_id=dataset.collection_id,
        sample_id=image.sample_id,
        annotation_label_id=label.annotation_label_id,
    )

    deleted_count = annotation_resolver.delete_all_by_annotation_label_id(
        session=db_session,
        annotation_label_id=uuid4(),
    )

    assert deleted_count == 0
    assert annotation_resolver.get_by_id(db_session, annotation.sample_id) is not None
