"""Filtering functionality for annotations."""

from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import and_, or_
from sqlalchemy.orm import Mapped, aliased
from sqlalchemy.sql.elements import ColumnElement
from sqlmodel import col, select
from sqlmodel.sql.expression import SelectOfScalar

from lightly_studio.database import db_array
from lightly_studio.models.annotation.annotation_base import AnnotationBaseTable, AnnotationType
from lightly_studio.models.annotation.object_detection import ObjectDetectionAnnotationTable
from lightly_studio.models.annotation.segmentation import SegmentationAnnotationTable
from lightly_studio.models.sample import SampleTable
from lightly_studio.models.tag import TagTable
from lightly_studio.resolvers.grid_filter_base import GridFilterBase
from lightly_studio.type_definitions import QueryType


class AnnotationConfidenceFilter(BaseModel):
    """Confidence constraint applying only to one annotation label.

    Annotations of other labels are unaffected by this constraint.
    """

    annotation_label_id: UUID = Field(description="Label this constraint applies to")
    min_confidence: float | None = Field(
        default=None, ge=0.0, le=1.0, description="Minimum confidence (inclusive)"
    )
    max_confidence: float | None = Field(
        default=None, ge=0.0, le=1.0, description="Maximum confidence (inclusive)"
    )
    include_unscored: bool = Field(
        default=True, description="Whether annotations without a confidence match"
    )

    def condition(self) -> ColumnElement[bool] | None:
        """Boolean clause over the confidence column; None if a no-op."""
        parts = []
        if self.min_confidence is not None:
            parts.append(col(AnnotationBaseTable.confidence) >= self.min_confidence)
        if self.max_confidence is not None:
            parts.append(col(AnnotationBaseTable.confidence) <= self.max_confidence)
        if not parts:
            if self.include_unscored:
                return None
            return col(AnnotationBaseTable.confidence).is_not(None)
        # SQL comparisons against NULL are never true, so unscored annotations
        # drop out of the range clause on their own.
        scored = and_(*parts)
        if self.include_unscored:
            return or_(scored, col(AnnotationBaseTable.confidence).is_(None))
        return scored


class AnnotationSizeFilter(BaseModel):
    """Size constraint on the bounding box of detections and segmentation masks.

    Size is the square root of the box area in pixels, i.e. the side length of
    a square with the same area. Annotations without a box (classifications)
    are not constrained.
    """

    min_size: float | None = Field(
        default=None, ge=0.0, description="Minimum sqrt(width*height) in pixels (inclusive)"
    )
    max_size: float | None = Field(
        default=None, ge=0.0, description="Maximum sqrt(width*height) in pixels (inclusive)"
    )

    def is_active(self) -> bool:
        """Whether any bound is set."""
        return self.min_size is not None or self.max_size is not None

    def condition(self) -> ColumnElement[bool] | None:
        """Boolean clause over the detail tables' box area; None if a no-op.

        Compared as area against the squared bounds so the SQL stays a plain
        multiplication.
        """
        if not self.is_active():
            return None

        def area_clause(width: Mapped[int], height: Mapped[int]) -> ColumnElement[bool]:
            parts = []
            if self.min_size is not None:
                parts.append((width * height) >= self.min_size * self.min_size)
            if self.max_size is not None:
                parts.append((width * height) <= self.max_size * self.max_size)
            return and_(*parts)

        object_detection_match = (
            select(ObjectDetectionAnnotationTable.sample_id)
            .where(
                col(ObjectDetectionAnnotationTable.sample_id) == col(AnnotationBaseTable.sample_id)
            )
            .where(
                area_clause(
                    col(ObjectDetectionAnnotationTable.width),
                    col(ObjectDetectionAnnotationTable.height),
                )
            )
            .exists()
        )
        segmentation_match = (
            select(SegmentationAnnotationTable.sample_id)
            .where(col(SegmentationAnnotationTable.sample_id) == col(AnnotationBaseTable.sample_id))
            .where(
                area_clause(
                    col(SegmentationAnnotationTable.width),
                    col(SegmentationAnnotationTable.height),
                )
            )
            .exists()
        )
        sized_types = [AnnotationType.OBJECT_DETECTION, AnnotationType.SEGMENTATION_MASK]
        return or_(
            col(AnnotationBaseTable.annotation_type).not_in(sized_types),
            object_detection_match,
            segmentation_match,
        )


class AnnotationsFilter(GridFilterBase):
    """Handles filtering for annotation queries."""

    filter_type: Literal["annotations"] = "annotations"
    annotation_types: list[AnnotationType] | None = Field(
        default=None,
        description="Types of annotation to filter (e.g., 'object_detection')",
    )
    collection_ids: list[UUID] | None = Field(default=None, description="List of collection UUIDs")
    annotation_label_ids: list[UUID] | None = Field(
        default=None, description="List of annotation label UUIDs"
    )
    tag_ids: list[UUID] | None = Field(default=None, description="List of tag UUIDs")
    not_tag_ids: list[UUID] | None = Field(default=None, description="List of tag UUIDs to exclude")
    sample_ids: list[UUID] | None = Field(
        default=None, description="List of annotation sample UUIDs to restrict to"
    )
    confidence_filters: list[AnnotationConfidenceFilter] | None = Field(
        default=None,
        description="Per-label confidence constraints; labels without an entry are unconstrained",
    )
    size_filter: AnnotationSizeFilter | None = Field(
        default=None,
        description=(
            "Box size constraint (sqrt of area, px) on detections and segmentation masks; "
            "classifications are unaffected"
        ),
    )

    def apply(
        self,
        query: QueryType,
    ) -> QueryType:
        """Apply filters to an annotation query.

        Args:
            query: The base query to apply filters to
            annotation_table: The SQLModel table class for the annotation type

        Returns:
            The query with filters applied
        """
        if not self._has_predicates():
            # Skip the unused join; it would only add a redundant sample scan.
            return query
        # TODO(Michal, 06/2026): When predicates are set this aliased join scans
        # sample a second time (the base query already joined it for collection
        # scoping). Reuse the base join instead of aliasing a new one.
        annotation_sample = aliased(SampleTable)
        query = query.join(annotation_sample, AnnotationBaseTable.sample)
        return self._apply_annotation_filters(
            query=query,
            annotation_sample=annotation_sample,
        )

    def apply_to_parent_sample_query(
        self,
        query: QueryType,
        sample_id_column: Mapped[UUID],
    ) -> QueryType:
        """Filter a parent-sample query by annotation criteria.

        This is used when the base query returns samples, but the filter itself
        is defined on annotations. The sample query is constrained to the parent
        sample ids of annotations matching this filter.
        """
        annotation_sample = aliased(SampleTable)
        sample_ids_subquery = select(AnnotationBaseTable.parent_sample_id).join(
            annotation_sample,
            AnnotationBaseTable.sample,
        )
        sample_ids_subquery = self._apply_annotation_filters(
            query=sample_ids_subquery,
            annotation_sample=annotation_sample,
        )
        return query.where(sample_id_column.in_(sample_ids_subquery.distinct()))

    def _has_predicates(self) -> bool:
        """Whether any filtering predicate is set."""
        return bool(
            self.collection_ids
            or self.annotation_label_ids
            or self.tag_ids
            or self.not_tag_ids
            or self.annotation_types
            or self.sample_ids
            or self.confidence_filters
            or (self.size_filter is not None and self.size_filter.is_active())
        )

    def confidence_predicate(self) -> ColumnElement[bool] | None:
        """Per-label confidence clause; neutral for labels without an entry.

        Built as a conjunction of implications: an annotation either has a
        different label than the constrained one, or it satisfies that label's
        confidence condition. This keeps the clause safe to apply directly to
        queries counting annotations of all labels.
        """
        if not self.confidence_filters:
            return None
        per_label = []
        for confidence_filter in self.confidence_filters:
            condition = confidence_filter.condition()
            if condition is None:
                continue
            per_label.append(
                or_(
                    col(AnnotationBaseTable.annotation_label_id)
                    != confidence_filter.annotation_label_id,
                    condition,
                )
            )
        if not per_label:
            return None
        return and_(*per_label)

    def _apply_annotation_filters(
        self,
        query: QueryType,
        annotation_sample: type[SampleTable],
    ) -> QueryType:
        """Apply the shared annotation predicates to a joined query.

        Both `apply()` and `apply_to_parent_sample_query()` call this helper so
        the annotation filtering rules live in one place.
        """
        # Filter by collection
        if self.collection_ids:
            query = query.where(
                db_array.in_array(
                    column=col(annotation_sample.collection_id),
                    values=self.collection_ids,
                )
            )

        # Filter by annotation sample ids (e.g. embedding plot selection)
        if self.sample_ids:
            query = query.where(
                db_array.in_array(
                    column=col(annotation_sample.sample_id),
                    values=self.sample_ids,
                )
            )

        # Filter by annotation label
        if self.annotation_label_ids:
            query = query.where(
                db_array.in_array(
                    column=col(AnnotationBaseTable.annotation_label_id),
                    values=self.annotation_label_ids,
                )
            )

        # Filter by tags
        if self.tag_ids:
            query = query.where(
                annotation_sample.tags.any(
                    db_array.in_array(column=col(TagTable.tag_id), values=self.tag_ids)
                )
            )

        # Exclude annotations carrying any of these tags
        if self.not_tag_ids:
            query = query.where(
                ~annotation_sample.tags.any(
                    db_array.in_array(column=col(TagTable.tag_id), values=self.not_tag_ids)
                )
            )

        # Filter by annotation type
        if self.annotation_types:
            query = query.where(col(AnnotationBaseTable.annotation_type).in_(self.annotation_types))

        # Filter by per-label confidence
        confidence_predicate = self.confidence_predicate()
        if confidence_predicate is not None:
            query = query.where(confidence_predicate)

        # Filter by box size
        size_condition = self.size_filter.condition() if self.size_filter else None
        if size_condition is not None:
            query = query.where(size_condition)

        return query

    def _select_sample_ids(self) -> SelectOfScalar[UUID]:
        return select(AnnotationBaseTable.sample_id).join(AnnotationBaseTable.sample)
