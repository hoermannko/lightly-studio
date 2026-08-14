"""API route for interactive point-prompt segmentation (SAM)."""

from __future__ import annotations

import logging
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Path
from pydantic import BaseModel, Field

from lightly_studio.api.routes.api.collection import get_and_validate_collection_id
from lightly_studio.api.routes.api.status import (
    HTTP_STATUS_NOT_FOUND,
    HTTP_STATUS_SERVICE_UNAVAILABLE,
    HTTP_STATUS_UNPROCESSABLE_ENTITY,
)
from lightly_studio.database.db_manager import SessionDep
from lightly_studio.models.collection import CollectionTable
from lightly_studio.resolvers import image_resolver
from lightly_studio.services import interactive_segmentation

logger = logging.getLogger(__name__)

interactive_segmentation_router = APIRouter()


class InteractiveSegmentationPoint(BaseModel):
    """A point prompt in image pixel coordinates."""

    x: float = Field(ge=0, description="X coordinate in image pixels")
    y: float = Field(ge=0, description="Y coordinate in image pixels")
    positive: bool = Field(
        default=True,
        description="True includes the region under the point, False excludes it",
    )


class InteractiveSegmentationRequest(BaseModel):
    """Point prompts for one segmentation request."""

    points: list[InteractiveSegmentationPoint] = Field(
        min_length=1, description="Point prompts; at least one is required"
    )


class InteractiveSegmentationResponse(BaseModel):
    """The best mask for the given point prompts."""

    segmentation_mask: list[int] = Field(
        description="Full-image row-wise run-length encoding, starting with a background run"
    )
    x: int
    y: int
    width: int
    height: int
    score: float = Field(description="Predicted mask quality (IoU estimate) in [0, 1]")


@interactive_segmentation_router.post(
    "/collections/{collection_id}/samples/{sample_id}/interactive_segmentation"
)
def run_interactive_segmentation(
    request: InteractiveSegmentationRequest,
    session: SessionDep,
    _collection: Annotated[
        CollectionTable,
        Path(title="collection Id"),
        Depends(get_and_validate_collection_id),
    ],
    sample_id: Annotated[UUID, Path(title="Sample ID", description="Image sample to segment")],
) -> InteractiveSegmentationResponse:
    """Segment an image from point prompts using SAM."""
    image = image_resolver.get_by_id(session=session, sample_id=sample_id)
    if image is None:
        raise HTTPException(
            status_code=HTTP_STATUS_NOT_FOUND,
            detail="Image sample not found",
        )

    try:
        result = interactive_segmentation.segment(
            sample_id=sample_id,
            image_path=image.file_path_abs,
            points=[
                interactive_segmentation.PointPrompt(x=point.x, y=point.y, positive=point.positive)
                for point in request.points
            ],
        )
    except interactive_segmentation.InteractiveSegmentationUnavailableError as exc:
        raise HTTPException(status_code=HTTP_STATUS_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except interactive_segmentation.EmptyMaskError as exc:
        raise HTTPException(status_code=HTTP_STATUS_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    return InteractiveSegmentationResponse(
        segmentation_mask=result.segmentation_mask,
        x=result.x,
        y=result.y,
        width=result.width,
        height=result.height,
        score=result.score,
    )
