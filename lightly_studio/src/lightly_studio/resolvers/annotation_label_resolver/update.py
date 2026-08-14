"""Update annotation label functionality."""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from sqlalchemy import text
from sqlmodel import Session

from lightly_studio.models.annotation_label import (
    AnnotationLabelCreate,
    AnnotationLabelTable,
)

from .get_by_id import get_by_id

logger = logging.getLogger(__name__)

# Tables holding foreign keys onto annotation_base.sample_id. Their rows must be
# moved out of the way while the annotations are repointed (see update()).
_ANNOTATION_BASE_REFERENCES: list[tuple[str, list[str]]] = [
    ("object_detection_annotation", ["sample_id"]),
    ("segmentation_annotation", ["sample_id"]),
    ("evaluation_annotation_metric", ["pred_annotation_id", "gt_annotation_id"]),
]

_AFFECTED_SUBQUERY = (
    "(SELECT sample_id FROM annotation_base WHERE annotation_label_id = :old_label_id)"
)


def update(
    session: Session, label_id: UUID, label_data: AnnotationLabelCreate
) -> AnnotationLabelTable | None:
    """Rename an existing annotation label.

    DuckDB executes an UPDATE of an indexed column as DELETE + INSERT of the
    whole row and rejects it while the row is referenced by a foreign key. That
    rules out both a plain rename (annotation_label_name is part of a UNIQUE
    index and annotations reference the label) and a direct repoint of
    annotation_base.annotation_label_id (the detail tables reference
    annotation_base.sample_id). The checks are also over-eager within a single
    transaction, so the workaround needs separate commits:

    1. insert a label row with the new name,
    2. buffer + delete the rows referencing the affected annotations,
    3. repoint the annotations to the new label,
    4. reinsert the buffered rows,
    5. drop the old label row.

    The label therefore gets a NEW annotation_label_id.

    Args:
        session (Session): The database session.
        label_id (UUID): The identifier of the annotation label to update.
        label_data (AnnotationLabelCreate): The new data.

    Returns:
        AnnotationLabelTable | None: The renamed annotation label (with a new
        annotation_label_id) if the label exists, otherwise None.
    """
    label = get_by_id(session=session, label_id=label_id)
    if not label:
        return None

    if label.annotation_label_name == label_data.annotation_label_name:
        return label

    new_label = AnnotationLabelTable(
        dataset_id=label.dataset_id,
        annotation_label_name=label_data.annotation_label_name,
    )
    session.add(new_label)
    session.commit()
    session.refresh(new_label)

    params = {"old_label_id": label_id}
    buffered_rows: list[tuple[str, list[str], list[dict[str, Any]]]] = []
    for table, ref_columns in _ANNOTATION_BASE_REFERENCES:
        condition = " OR ".join(f"{column} IN {_AFFECTED_SUBQUERY}" for column in ref_columns)
        rows = [
            dict(row)
            for row in session.execute(text(f"SELECT * FROM {table} WHERE {condition}"), params)
            .mappings()
            .all()
        ]
        if not rows:
            continue
        buffered_rows.append((table, list(rows[0].keys()), rows))
        session.execute(text(f"DELETE FROM {table} WHERE {condition}"), params)
    session.commit()

    try:
        session.execute(
            text(
                "UPDATE annotation_base SET annotation_label_id = :new_label_id "
                "WHERE annotation_label_id = :old_label_id"
            ),
            {**params, "new_label_id": new_label.annotation_label_id},
        )
        session.commit()
    except Exception:
        # Restore the buffered rows so the failed rename leaves no gap.
        session.rollback()
        _reinsert_buffered_rows(session=session, buffered_rows=buffered_rows)
        session.delete(new_label)
        session.commit()
        raise

    _reinsert_buffered_rows(session=session, buffered_rows=buffered_rows)

    session.delete(label)
    session.commit()
    session.refresh(new_label)
    return new_label


def _reinsert_buffered_rows(
    session: Session, buffered_rows: list[tuple[str, list[str], list[dict[str, Any]]]]
) -> None:
    """Reinsert rows buffered during the annotation repoint, one commit total."""
    for table, columns, rows in buffered_rows:
        column_list = ", ".join(columns)
        value_list = ", ".join(f":{column}" for column in columns)
        session.execute(
            text(f"INSERT INTO {table} ({column_list}) VALUES ({value_list})"),
            rows,
        )
    session.commit()
