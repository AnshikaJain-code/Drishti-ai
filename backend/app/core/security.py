from datetime import datetime, timedelta, timezone
import secrets
from uuid import UUID

import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from app.core.config import settings

_password_hasher = PasswordHash.recommended()
_dummy_password_hash = _password_hasher.hash(secrets.token_urlsafe(32))


class AuthenticationConfigurationError(Exception):
    """Authentication cannot operate because required settings are missing."""


class InvalidAccessTokenError(Exception):
    """A bearer token is expired, malformed, or invalid."""


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return _password_hasher.verify(password, password_hash)


def verify_unknown_password(password: str) -> None:
    _password_hasher.verify(password, _dummy_password_hash)


def _jwt_secret() -> str:
    configured_secret = settings.jwt_secret_key
    if configured_secret is None:
        raise AuthenticationConfigurationError(
            "JWT_SECRET_KEY must be configured."
        )

    secret = configured_secret.get_secret_value()
    minimum_secret_bytes = {
        "HS256": 32,
        "HS384": 48,
        "HS512": 64,
    }[settings.jwt_algorithm]
    if len(secret.encode("utf-8")) < minimum_secret_bytes:
        raise AuthenticationConfigurationError(
            "JWT_SECRET_KEY is too short for the configured JWT algorithm."
        )
    return secret


def create_access_token(
    subject: UUID,
    *,
    expires_delta: timedelta | None = None,
) -> str:
    now = datetime.now(timezone.utc)
    expiry = (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.access_token_expire_minutes)
    )
    claims = {
        "sub": str(subject),
        "iat": now,
        "exp": now + expiry,
        "token_type": "access",
    }
    return jwt.encode(
        claims,
        _jwt_secret(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str) -> UUID:
    try:
        claims = jwt.decode(
            token,
            _jwt_secret(),
            algorithms=[settings.jwt_algorithm],
            options={
                "require": ["exp", "iat", "sub", "token_type"],
            },
        )
    except AuthenticationConfigurationError:
        raise
    except InvalidTokenError as error:
        raise InvalidAccessTokenError from error

    if claims.get("token_type") != "access":
        raise InvalidAccessTokenError

    subject = claims.get("sub")
    if not isinstance(subject, str):
        raise InvalidAccessTokenError

    try:
        return UUID(subject)
    except ValueError as error:
        raise InvalidAccessTokenError from error
