"""Tests for annotation filtering functionality."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from uuid import UUID

import pytest
from sqlmodel import Session
from sqlmodel.sql.expression import SelectOfScalar

from lightly_studio.api.routes.api.validators import Paginated
from lightly_studio.models.annotation.annotation_base import (
    AnnotationBaseTable,
    AnnotationCreate,
    AnnotationType,
)
from lightly_studio.resolvers import annotation_resolver
from lightly_studio.resolvers import annotation_resolver as annotations_resolver
from lightly_studio.resolvers.annotations.annotations_filter import (
    AnnotationConfidenceFilter,
    AnnotationsFilter,
    AnnotationSizeFilter,
)
from tests.helpers_resolvers import (
    create_annotation,
    create_annotation_label,
    create_collection,
    create_image,
    create_tag,
)


def test_build_sample_ids_query__unfiltered_joins_sample_once() -> None:
    """An empty filter must not add the predicate-only aliased ``sample`` join."""
    query = AnnotationsFilter().build_sample_ids_query(collection_id=uuid.uuid4())

    assert _count_sample_joins(query) == 1


def test_build_sample_ids_query__filtered_joins_sample_for_predicates() -> None:
    """A filter with predicates still joins ``sample`` to apply them."""
    query = AnnotationsFilter(
        annotation_types=[AnnotationType.OBJECT_DETECTION]
    ).build_sample_ids_query(collection_id=uuid.uuid4())

    assert _count_sample_joins(query) == 2


@pytest.fixture
def filter_test_data(
    db_session: Session,
) -> tuple[AnnotationBaseTable, AnnotationBaseTable]:
    """Create test data for filter tests."""
    # Create collections
    collection1 = create_collection(session=db_session)
    collection2 = create_collection(session=db_session, collection_name="collection2")

    # Create samples
    image1 = create_image(
        session=db_session,
        collection_id=collection1.collection_id,
        file_path_abs="/path/to/sample1.png",
    )
    image2 = create_image(
        session=db_session,
        collection_id=collection2.collection_id,
        file_path_abs="/path/to/sample2.png",
    )

    # Create labels
    label1 = create_annotation_label(
        session=db_session, root_collection_id=collection1.collection_id, label_name="label1"
    )
    label2 = create_annotation_label(
        session=db_session, root_collection_id=collection2.collection_id, label_name="label2"
    )

    # Create tags
    tag1 = create_tag(session=db_session, collection_id=collection1.collection_id, tag_name="tag1")
    tag2 = create_tag(session=db_session, collection_id=collection2.collection_id, tag_name="tag2")

    # Create annotations for collection1
    annotation1_id = annotation_resolver.create_many(
        session=db_session,
        parent_collection_id=collection1.collection_id,
        annotations=[
            AnnotationCreate(
                annotation_label_id=label1.annotation_label_id,
                parent_sample_id=image1.sample_id,
                annotation_type=AnnotationType.OBJECT_DETECTION,
                x=0,
                y=0,
                width=100,
                height=100,
            )
        ],
    )[0]
    # Create annotations for collection2
    annotation2_id = annotation_resolver.create_many(
        session=db_session,
        parent_collection_id=collection2.collection_id,
        annotations=[
            AnnotationCreate(
                annotation_label_id=label2.annotation_label_id,
                parent_sample_id=image2.sample_id,
                annotation_type=AnnotationType.SEGMENTATION_MASK,
                segmentation_mask=[1, 2, 3, 4, 5],
                x=0,
                y=0,
                width=100,
                height=100,
            ),
        ],
    )[0]
    annotation1 = annotation_resolver.get_by_id(session=db_session, annotation_id=annotation1_id)
    assert annotation1
    annotation2 = annotation_resolver.get_by_id(session=db_session, annotation_id=annotation2_id)
    assert annotation2

    # Add tags to annotations
    annotation1.sample.tags.append(tag1)
    annotation2.sample.tags.append(tag2)
    db_session.commit()

    return annotation1, annotation2


def test_filter_by_collection(
    db_session: Session,
    filter_test_data: tuple[AnnotationBaseTable, AnnotationBaseTable],
) -> None:
    """Test filtering annotations by collection."""
    annotation1, _ = filter_test_data

    # Test filtering by collection
    collection_filter = AnnotationsFilter(collection_ids=[annotation1.sample.collection_id])
    filtered_annotations = annotations_resolver.get_all(
        session=db_session, filters=collection_filter
    ).annotations
    assert len(filtered_annotations) == 1
    assert filtered_annotations[0].sample.collection_id == annotation1.sample.collection_id


def test_filter_by_label(
    db_session: Session,
    filter_test_data: tuple[AnnotationBaseTable, AnnotationBaseTable],
) -> None:
    """Test filtering annotations by label."""
    annotation1, _ = filter_test_data

    # Test filtering by label
    label_filter = AnnotationsFilter(annotation_label_ids=[annotation1.annotation_label_id])
    filtered_annotations = annotations_resolver.get_all(
        session=db_session, filters=label_filter
    ).annotations
    assert len(filtered_annotations) == 1
    assert filtered_annotations[0].annotation_label_id == annotation1.annotation_label_id


def test_filter_by_tag(
    db_session: Session,
    filter_test_data: tuple[AnnotationBaseTable, AnnotationBaseTable],
) -> None:
    """Test filtering annotations by tag."""
    annotation1, _ = filter_test_data

    # Test filtering by tag
    tag_filter = AnnotationsFilter(tag_ids=[annotation1.sample.tags[0].tag_id])
    filtered_annotations = annotations_resolver.get_all(
        session=db_session, filters=tag_filter
    ).annotations
    assert len(filtered_annotations) == 1
    assert filtered_annotations[0].sample_id == annotation1.sample_id


def test_filter_by_not_tag(
    db_session: Session,
    filter_test_data: tuple[AnnotationBaseTable, AnnotationBaseTable],
) -> None:
    """Test excluding annotations by tag."""
    annotation1, annotation2 = filter_test_data

    # Excluding annotation1's tag leaves only annotation2.
    not_tag_filter = AnnotationsFilter(not_tag_ids=[annotation1.sample.tags[0].tag_id])
    filtered_annotations = annotations_resolver.get_all(
        session=db_session, filters=not_tag_filter
    ).annotations
    assert len(filtered_annotations) == 1
    assert filtered_annotations[0].sample_id == annotation2.sample_id


def test_pagination(
    db_session: Session,
    filter_test_data: tuple[AnnotationBaseTable, AnnotationBaseTable],  # noqa: ARG001
) -> None:
    """Test pagination of annotations."""
    # Test pagination
    pagination = Paginated(offset=0, limit=1)
    paginated_annotations = annotations_resolver.get_all(
        session=db_session, pagination=pagination
    ).annotations
    assert len(paginated_annotations) == 1


def test_combined_filters(
    db_session: Session,
    filter_test_data: tuple[AnnotationBaseTable, AnnotationBaseTable],
) -> None:
    """Test combining multiple filters."""
    annotation1, _ = filter_test_data

    # Test combined filters
    combined_filter = AnnotationsFilter(
        collection_ids=[annotation1.sample.collection_id],
        annotation_label_ids=[annotation1.annotation_label_id],
        annotation_tag_ids=[annotation1.sample.tags[0].tag_id],
    )
    filtered_annotations = annotations_resolver.get_all(
        session=db_session, filters=combined_filter
    ).annotations
    assert len(filtered_annotations) == 1
    assert filtered_annotations[0].sample_id == annotation1.sample_id


def _count_sample_joins(query: SelectOfScalar[UUID]) -> int:
    """Count how many times ``sample`` is joined in the compiled query."""
    sql = str(query.compile(compile_kwargs={"literal_binds": True})).lower()
    return sql.count("join sample")


@dataclass
class _ConfidenceTestData:
    label1_id: UUID
    label2_id: UUID
    low: AnnotationBaseTable  # label1, confidence 0.3
    high: AnnotationBaseTable  # label1, confidence 0.9
    unscored: AnnotationBaseTable  # label1, confidence None
    other: AnnotationBaseTable  # label2, confidence 0.2


@pytest.fixture
def confidence_test_data(db_session: Session) -> _ConfidenceTestData:
    """One collection; label1 with confidences 0.3/0.9/None, label2 with 0.2."""
    collection = create_collection(session=db_session)
    collection_id = collection.collection_id
    image = create_image(
        session=db_session,
        collection_id=collection_id,
        file_path_abs="/path/to/confidence_sample.png",
    )
    label1 = create_annotation_label(
        session=db_session, root_collection_id=collection_id, label_name="scored"
    )
    label2 = create_annotation_label(
        session=db_session, root_collection_id=collection_id, label_name="other"
    )

    def _annotation(label_id: UUID, confidence: float | None) -> AnnotationBaseTable:
        return create_annotation(
            session=db_session,
            collection_id=collection_id,
            sample_id=image.sample_id,
            annotation_label_id=label_id,
            annotation_data={"confidence": confidence},
        )

    return _ConfidenceTestData(
        label1_id=label1.annotation_label_id,
        label2_id=label2.annotation_label_id,
        low=_annotation(label1.annotation_label_id, 0.3),
        high=_annotation(label1.annotation_label_id, 0.9),
        unscored=_annotation(label1.annotation_label_id, None),
        other=_annotation(label2.annotation_label_id, 0.2),
    )


def test_confidence_filter__range_excludes_unscored(
    db_session: Session,
    confidence_test_data: _ConfidenceTestData,
) -> None:
    """A range without unscored keeps only annotations inside the range."""
    data = confidence_test_data
    filters = AnnotationsFilter(
        annotation_label_ids=[data.label1_id],
        confidence_filters=[
            AnnotationConfidenceFilter(
                annotation_label_id=data.label1_id,
                min_confidence=0.5,
                max_confidence=1.0,
                include_unscored=False,
            )
        ],
    )
    result = annotations_resolver.get_all(session=db_session, filters=filters).annotations
    assert {a.sample_id for a in result} == {data.high.sample_id}


def test_confidence_filter__range_includes_unscored(
    db_session: Session,
    confidence_test_data: _ConfidenceTestData,
) -> None:
    """Including unscored adds NULL-confidence annotations to the range matches."""
    data = confidence_test_data
    filters = AnnotationsFilter(
        annotation_label_ids=[data.label1_id],
        confidence_filters=[
            AnnotationConfidenceFilter(
                annotation_label_id=data.label1_id,
                min_confidence=0.5,
                max_confidence=1.0,
                include_unscored=True,
            )
        ],
    )
    result = annotations_resolver.get_all(session=db_session, filters=filters).annotations
    assert {a.sample_id for a in result} == {data.high.sample_id, data.unscored.sample_id}


def test_confidence_filter__full_range_excludes_unscored_only(
    db_session: Session,
    confidence_test_data: _ConfidenceTestData,
) -> None:
    """Without a range, excluding unscored drops only NULL-confidence annotations."""
    data = confidence_test_data
    filters = AnnotationsFilter(
        annotation_label_ids=[data.label1_id],
        confidence_filters=[
            AnnotationConfidenceFilter(
                annotation_label_id=data.label1_id,
                include_unscored=False,
            )
        ],
    )
    result = annotations_resolver.get_all(session=db_session, filters=filters).annotations
    assert {a.sample_id for a in result} == {data.low.sample_id, data.high.sample_id}


def test_confidence_filter__label_neutral(
    db_session: Session,
    confidence_test_data: _ConfidenceTestData,
) -> None:
    """A constraint on one label leaves annotations of other labels untouched."""
    data = confidence_test_data
    filters = AnnotationsFilter(
        confidence_filters=[
            AnnotationConfidenceFilter(
                annotation_label_id=data.label1_id,
                min_confidence=0.5,
                include_unscored=False,
            )
        ],
    )
    result = annotations_resolver.get_all(session=db_session, filters=filters).annotations
    # label2's 0.2 annotation passes despite being below the label1 minimum.
    assert {a.sample_id for a in result} == {data.high.sample_id, data.other.sample_id}


def test_confidence_filter__noop_entry_equals_label_filter(
    db_session: Session,
    confidence_test_data: _ConfidenceTestData,
) -> None:
    """A default entry (no range, unscored included) behaves like no entry."""
    data = confidence_test_data
    filters = AnnotationsFilter(
        annotation_label_ids=[data.label1_id],
        confidence_filters=[AnnotationConfidenceFilter(annotation_label_id=data.label1_id)],
    )
    result = annotations_resolver.get_all(session=db_session, filters=filters).annotations
    assert {a.sample_id for a in result} == {
        data.low.sample_id,
        data.high.sample_id,
        data.unscored.sample_id,
    }


@dataclass
class _SizeTestData:
    tiny: AnnotationBaseTable  # detection 10x10 (size 10)
    large: AnnotationBaseTable  # detection 100x100 (size 100)
    mask: AnnotationBaseTable  # segmentation 50x40 (size ~44.7)
    classification: AnnotationBaseTable  # no box


@pytest.fixture
def size_test_data(db_session: Session) -> _SizeTestData:
    """One collection; detections of 10x10 and 100x100, a 50x40 mask, a classification."""
    collection = create_collection(session=db_session)
    collection_id = collection.collection_id
    image = create_image(
        session=db_session,
        collection_id=collection_id,
        file_path_abs="/path/to/size_sample.png",
    )
    label = create_annotation_label(
        session=db_session, root_collection_id=collection_id, label_name="sized"
    )

    def _detection(width: int, height: int) -> AnnotationBaseTable:
        return create_annotation(
            session=db_session,
            collection_id=collection_id,
            sample_id=image.sample_id,
            annotation_label_id=label.annotation_label_id,
            annotation_data={"x": 0, "y": 0, "width": width, "height": height},
        )

    mask = create_annotation(
        session=db_session,
        collection_id=collection_id,
        sample_id=image.sample_id,
        annotation_label_id=label.annotation_label_id,
        annotation_type=AnnotationType.SEGMENTATION_MASK,
        annotation_data={
            "x": 0,
            "y": 0,
            "width": 50,
            "height": 40,
            "segmentation_mask": [0, 2000],
        },
    )
    classification = create_annotation(
        session=db_session,
        collection_id=collection_id,
        sample_id=image.sample_id,
        annotation_label_id=label.annotation_label_id,
        annotation_type=AnnotationType.CLASSIFICATION,
    )

    return _SizeTestData(
        tiny=_detection(10, 10),
        large=_detection(100, 100),
        mask=mask,
        classification=classification,
    )


def test_size_filter__min_only(db_session: Session, size_test_data: _SizeTestData) -> None:
    """A minimum size drops boxes and masks below it; classifications stay."""
    data = size_test_data
    filters = AnnotationsFilter(size_filter=AnnotationSizeFilter(min_size=20))
    result = annotations_resolver.get_all(session=db_session, filters=filters).annotations
    assert {a.sample_id for a in result} == {
        data.large.sample_id,
        data.mask.sample_id,
        data.classification.sample_id,
    }


def test_size_filter__max_only(db_session: Session, size_test_data: _SizeTestData) -> None:
    """A maximum size drops boxes and masks above it; classifications stay."""
    data = size_test_data
    filters = AnnotationsFilter(size_filter=AnnotationSizeFilter(max_size=20))
    result = annotations_resolver.get_all(session=db_session, filters=filters).annotations
    assert {a.sample_id for a in result} == {
        data.tiny.sample_id,
        data.classification.sample_id,
    }


def test_size_filter__range(db_session: Session, size_test_data: _SizeTestData) -> None:
    """A range keeps only annotations whose sqrt(area) lies inside it."""
    data = size_test_data
    filters = AnnotationsFilter(size_filter=AnnotationSizeFilter(min_size=30, max_size=60))
    result = annotations_resolver.get_all(session=db_session, filters=filters).annotations
    assert {a.sample_id for a in result} == {
        data.mask.sample_id,
        data.classification.sample_id,
    }


def test_size_filter__inactive_is_noop(db_session: Session, size_test_data: _SizeTestData) -> None:
    """A size filter without bounds matches everything."""
    data = size_test_data
    filters = AnnotationsFilter(size_filter=AnnotationSizeFilter())
    result = annotations_resolver.get_all(session=db_session, filters=filters).annotations
    assert {a.sample_id for a in result} == {
        data.tiny.sample_id,
        data.large.sample_id,
        data.mask.sample_id,
        data.classification.sample_id,
    }


def test_size_filter__inactive_has_no_predicates() -> None:
    """A boundless size filter must not trigger the predicate-only sample join."""
    assert not AnnotationsFilter(size_filter=AnnotationSizeFilter())._has_predicates()
    assert AnnotationsFilter(size_filter=AnnotationSizeFilter(min_size=1))._has_predicates()
