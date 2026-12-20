from uuid import UUID

from pydantic import AwareDatetime, Field

from app.models.enums import ReviewDecision
from app.schemas.common import InputSchema, ORMResponseSchema, PartialUpdateSchema


class ReviewSubmission(InputSchema):
    decision: ReviewDecision = Field(
        description=(
            "Records a workflow review decision; it is not a professional "
            "safety certification."
        )
    )
    comments: str | None = None


class ReviewBase(InputSchema):
    task_id: UUID
    expert_id: UUID
    decision: ReviewDecision = Field(
        description=(
            "Records a workflow review decision; it is not a professional "
            "safety certification."
        )
    )
    comments: str | None = None


class ReviewCreate(ReviewBase):
    pass


class ReviewUpdate(PartialUpdateSchema):
    pass


class ReviewResponse(ORMResponseSchema):
    id: UUID
    task_id: UUID
    expert_id: UUID
    decision: ReviewDecision
    comments: str | None
    reviewed_at: AwareDatetime
