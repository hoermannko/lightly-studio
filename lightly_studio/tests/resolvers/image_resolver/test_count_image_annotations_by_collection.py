from __future__ import annotations

from dataclasses import dataclass

import pytest
from sqlmodel import Session

from lightly_studio.models.annotation_label import AnnotationLabelTable
from lightly_studio.models.collection import CollectionTable
from lightly_studio.resolvers import image_resolver
from lightly_studio.resolvers.annotations.annotations_filter import (
    AnnotationConfidenceFilter,
    AnnotationsFilter,
)
from lightly_studio.resolvers.image_filter import ImageFilter
from lightly_studio.resolvers.sample_resolver.sample_filter import SampleFilter
from tests.helpers_resolvers import (
    AnnotationDetails,
    create_annotation_label,
    create_annotations,
    create_collection,
    create_image,
)


@dataclass
class _TestData:
    collection: CollectionTable
    dog_label: AnnotationLabelTable
    cat_label: AnnotationLabelTable


@pytest.fixture
def test_data(db_session: Session) -> _TestData:
    collection = create_collection(session=db_session)
    collection_id = collection.collection_id

    image1 = create_image(
        session=db_session,
        collection_id=collection_id,
        file_path_abs="/path/to/sample1.png",
    )
    image2 = create_image(
        session=db_session,
        collection_id=collection_id,
        file_path_abs="/path/to/sample2.png",
    )

    dog_label = create_annotation_label(
        session=db_session,
        root_collection_id=collection_id,
        label_name="dog",
    )
    cat_label = create_annotation_label(
        session=db_session,
        root_collection_id=collection_id,
        label_name="cat",
    )

    create_annotations(
        session=db_session,
        collection_id=collection_id,
        annotations=[
            AnnotationDetails(
                sample_id=image1.sample_id,
                annotation_label_id=dog_label.annotation_label_id,
            ),
            AnnotationDetails(
                sample_id=image2.sample_id,
                annotation_label_id=dog_label.annotation_label_id,
            ),
            AnnotationDetails(
                sample_id=image1.sample_id,
                annotation_label_id=cat_label.annotation_label_id,
            ),
        ],
    )

    return _TestData(collection=collection, dog_label=dog_label, cat_label=cat_label)


def test_count_image_annotations_by_collection(db_session: Session, test_data: _TestData) -> None:
    annotation_counts = image_resolver.count_image_annotations_by_collection(
        session=db_session,
        collection_id=test_data.collection.collection_id,
    )

    assert len(annotation_counts) == 2
    annotation_dict = {label: current for (label, current, _) in annotation_counts}
    assert annotation_dict["dog"] == 2
    assert annotation_dict["cat"] == 1


def test_count_image_annotations_by_collection_with_filtering(
    db_session: Session,
    test_data: _TestData,
) -> None:
    collection_id = test_data.collection.collection_id

    counts = image_resolver.count_image_annotations_by_collection(
        session=db_session,
        collection_id=collection_id,
    )
    counts_dict = {label: (current, total) for label, current, total in counts}
    assert counts_dict["dog"] == (2, 2)
    assert counts_dict["cat"] == (1, 1)

    filtered_counts = image_resolver.count_image_annotations_by_collection(
        session=db_session,
        collection_id=collection_id,
        image_filter=ImageFilter(
            sample_filter=SampleFilter(
                annotations_filter=AnnotationsFilter(
                    annotation_label_ids=[test_data.dog_label.annotation_label_id]
                )
            )
        ),
    )
    filtered_dict = {label: (current, total) for label, current, total in filtered_counts}
    assert filtered_dict["dog"] == (2, 2)
    assert filtered_dict["cat"] == (1, 1)

    filtered_counts = image_resolver.count_image_annotations_by_collection(
        session=db_session,
        collection_id=collection_id,
        image_filter=ImageFilter(
            sample_filter=SampleFilter(
                annotations_filter=AnnotationsFilter(
                    annotation_label_ids=[test_data.cat_label.annotation_label_id]
                )
            )
        ),
    )
    filtered_dict = {label: (current, total) for label, current, total in filtered_counts}
    assert filtered_dict["dog"] == (1, 2)
    assert filtered_dict["cat"] == (1, 1)


def test_count_image_annotations_by_collection_with_confidence_filter(
    db_session: Session,
) -> None:
    """Per-label confidence constraints restrict both samples and counted rows."""
    collection = create_collection(session=db_session)
    collection_id = collection.collection_id

    image1 = create_image(
        session=db_session, collection_id=collection_id, file_path_abs="/path/to/conf1.png"
    )
    image2 = create_image(
        session=db_session, collection_id=collection_id, file_path_abs="/path/to/conf2.png"
    )
    dog_label = create_annotation_label(
        session=db_session, root_collection_id=collection_id, label_name="dog"
    )
    cat_label = create_annotation_label(
        session=db_session, root_collection_id=collection_id, label_name="cat"
    )

    # dog: 0.9 on image1, 0.3 and unscored on image2; cat: 0.2 on image1
    create_annotations(
        session=db_session,
        collection_id=collection_id,
        annotations=[
            AnnotationDetails(
                sample_id=image1.sample_id,
                annotation_label_id=dog_label.annotation_label_id,
                confidence=0.9,
            ),
            AnnotationDetails(
                sample_id=image2.sample_id,
                annotation_label_id=dog_label.annotation_label_id,
                confidence=0.3,
            ),
            AnnotationDetails(
                sample_id=image2.sample_id,
                annotation_label_id=dog_label.annotation_label_id,
            ),
            AnnotationDetails(
                sample_id=image1.sample_id,
                annotation_label_id=cat_label.annotation_label_id,
                confidence=0.2,
            ),
        ],
    )

    def _count(confidence_filter: AnnotationConfidenceFilter) -> dict[str, tuple[int, int]]:
        counts = image_resolver.count_image_annotations_by_collection(
            session=db_session,
            collection_id=collection_id,
            image_filter=ImageFilter(
                sample_filter=SampleFilter(
                    annotations_filter=AnnotationsFilter(
                        annotation_label_ids=[dog_label.annotation_label_id],
                        confidence_filters=[confidence_filter],
                    )
                )
            ),
        )
        return {label: (current, total) for label, current, total in counts}

    # Range without unscored: only image1 qualifies; only its 0.9 dog is counted.
    counts = _count(
        AnnotationConfidenceFilter(
            annotation_label_id=dog_label.annotation_label_id,
            min_confidence=0.5,
            include_unscored=False,
        )
    )
    assert counts["dog"] == (1, 3)
    # cat is only sample-restricted (image1), not confidence-restricted.
    assert counts["cat"] == (1, 1)

    # Range with unscored: image2 qualifies via its unscored dog; the 0.3 stays excluded.
    counts = _count(
        AnnotationConfidenceFilter(
            annotation_label_id=dog_label.annotation_label_id,
            min_confidence=0.5,
            include_unscored=True,
        )
    )
    assert counts["dog"] == (2, 3)
    assert counts["cat"] == (1, 1)

    # Full range without unscored: both images qualify; only the unscored dog drops out.
    counts = _count(
        AnnotationConfidenceFilter(
            annotation_label_id=dog_label.annotation_label_id,
            include_unscored=False,
        )
    )
    assert counts["dog"] == (2, 3)
    assert counts["cat"] == (1, 1)
