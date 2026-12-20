from typing import ClassVar

from pydantic import BaseModel, ConfigDict, JsonValue, model_validator

JsonObject = dict[str, JsonValue]


class InputSchema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class PartialUpdateSchema(InputSchema):
    non_nullable_fields: ClassVar[frozenset[str]] = frozenset()

    @model_validator(mode="before")
    @classmethod
    def reject_null_for_non_nullable_fields(cls, values: object) -> object:
        if isinstance(values, dict):
            null_fields = cls.non_nullable_fields.intersection(
                field_name
                for field_name, value in values.items()
                if value is None
            )
            if null_fields:
                field_names = ", ".join(sorted(null_fields))
                raise ValueError(f"{field_names} cannot be null")
        return values


class ORMResponseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)
