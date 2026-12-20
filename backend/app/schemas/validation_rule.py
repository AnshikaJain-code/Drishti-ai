from uuid import UUID

from pydantic import AwareDatetime, Field

from app.models.enums import RuleSeverity
from app.schemas.common import (
    InputSchema,
    JsonObject,
    ORMResponseSchema,
    PartialUpdateSchema,
)


class ValidationRuleBase(InputSchema):
    protocol_id: UUID
    rule_code: str = Field(min_length=1, max_length=255)
    description: str = Field(min_length=1)
    rule_definition: JsonObject = Field(default_factory=dict)
    severity: RuleSeverity = RuleSeverity.WARNING


class ValidationRuleCreate(ValidationRuleBase):
    pass


class ValidationRuleUpdate(PartialUpdateSchema):
    non_nullable_fields = frozenset({"description", "rule_definition", "severity"})

    description: str | None = Field(default=None, min_length=1)
    rule_definition: JsonObject | None = None
    severity: RuleSeverity | None = None


class ValidationRuleResponse(ORMResponseSchema):
    id: UUID
    protocol_id: UUID
    rule_code: str
    description: str
    rule_definition: JsonObject
    severity: RuleSeverity
    created_at: AwareDatetime
    updated_at: AwareDatetime
