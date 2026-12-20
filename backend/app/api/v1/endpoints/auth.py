from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import (
    AuthenticationConfigurationError,
    create_access_token,
    verify_password,
    verify_unknown_password,
)
from app.database.session import get_db
from app.models.user import User
from app.schemas.auth import AccessTokenResponse, LoginRequest

router = APIRouter(prefix="/auth", tags=["authentication"])


@router.post("/login", response_model=AccessTokenResponse)
def login(
    credentials: LoginRequest,
    db: Session = Depends(get_db),
) -> AccessTokenResponse:
    user = (
        db.query(User)
        .filter(User.email == credentials.email)
        .first()
    )
    password = credentials.password.get_secret_value()
    if user is None or user.password_hash is None:
        verify_unknown_password(password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    password_matches = verify_password(password, user.password_hash)
    if not password_matches or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        token = create_access_token(user.id)
    except AuthenticationConfigurationError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured.",
        ) from error
    return AccessTokenResponse(access_token=token)
