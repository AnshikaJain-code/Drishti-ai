from collections.abc import Callable
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import (
    AuthenticationConfigurationError,
    InvalidAccessTokenError,
    decode_access_token,
)
from app.database.session import get_db
from app.models.enums import TaskStatus, UserRole
from app.models.task import Task
from app.models.user import User

_bearer_scheme = HTTPBearer(auto_error=False)
_REVIEW_VISIBLE_STATUSES = {
    TaskStatus.SUBMITTED,
    TaskStatus.UNDER_REVIEW,
    TaskStatus.COMPLETED,
}


def _unauthorized() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication is required.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()

    try:
        user_id = decode_access_token(credentials.credentials)
    except AuthenticationConfigurationError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication is not configured.",
        ) from error
    except InvalidAccessTokenError as error:
        raise _unauthorized() from error

    user = db.query(User).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise _unauthorized()
    return user


def require_roles(*allowed_roles: UserRole) -> Callable[..., User]:
    def role_dependency(
        current_user: User = Depends(get_current_user),
    ) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current_user

    return role_dependency


def get_task_for_user(
    task_id: UUID,
    current_user: User,
    db: Session,
) -> Task:
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found.",
        )

    permitted = current_user.role is UserRole.ADMIN
    if current_user.role is UserRole.WORKER:
        permitted = task.assigned_worker_id == current_user.id
    elif current_user.role is UserRole.EXPERT:
        permitted = task.status in _REVIEW_VISIBLE_STATUSES

    if not permitted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found.",
        )
    return task


def review_visible_statuses() -> frozenset[TaskStatus]:
    return frozenset(_REVIEW_VISIBLE_STATUSES)
