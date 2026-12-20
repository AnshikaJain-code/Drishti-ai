from uuid import UUID

from pydantic import AwareDatetime, Field

from app.models.enums import ReadinessStatus
from app.schemas.common import (
    InputSchema,
    JsonObject,
    ORMResponseSchema,
    PartialUpdateSchema,
)


class TaskReportBase(InputSchema):
    task_id: UUID
    readiness_status: ReadinessStatus = Field(
        description=(
            "Workflow readiness for expert review; not a professional "
            "safety, medical, engineering, legal, or financial certification."
        )
    )
    summary: str | None = None
    report_data: JsonObject = Field(default_factory=dict)


class TaskReportCreate(TaskReportBase):
    pass


class TaskReportUpdate(PartialUpdateSchema):
    pass


class TaskReportResponse(ORMResponseSchema):
    id: UUID
    task_id: UUID
    readiness_status: ReadinessStatus
    summary: str | None
    report_data: JsonObject
    generated_at: AwareDatetime
