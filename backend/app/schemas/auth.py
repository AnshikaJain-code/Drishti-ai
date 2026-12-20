from pydantic import Field, SecretStr

from app.schemas.common import InputSchema


class LoginRequest(InputSchema):
    email: str = Field(
        min_length=3,
        max_length=320,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$",
    )
    password: SecretStr = Field(min_length=1, max_length=128)


class AccessTokenResponse(InputSchema):
    access_token: str
    token_type: str = "bearer"
