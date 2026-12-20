from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user, require_roles
from app.database.session import get_db
from app.models.enums import UserRole
from app.models.task_protocol import TaskProtocol
from app.models.user import User
from app.schemas.task_protocol import (
    TaskProtocolCreate,
    TaskProtocolResponse,
    TaskProtocolUpdate,
)

router = APIRouter(prefix="/protocols", tags=["protocols"])
PROTOCOL_VERSION_CONSTRAINT = "uq_task_protocol_name_version"


def _commit_or_raise_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        diagnostic = getattr(error.orig, "diag", None)
        if (
            getattr(diagnostic, "constraint_name", None)
            == PROTOCOL_VERSION_CONSTRAINT
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A protocol with this name and version already exists.",
            ) from error
        raise


@router.post(
    "/",
    response_model=TaskProtocolResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_protocol(
    protocol_data: TaskProtocolCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> TaskProtocol:
    existing_protocol = (
        db.query(TaskProtocol)
        .filter(
            TaskProtocol.name == protocol_data.name,
            TaskProtocol.version == protocol_data.version,
        )
        .first()
    )
    if existing_protocol is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A protocol with this name and version already exists.",
        )

    protocol = TaskProtocol(
        name=protocol_data.name,
        version=protocol_data.version,
        description=protocol_data.description,
        source_reference=protocol_data.source_reference,
        protocol_data=protocol_data.protocol_data,
    )
    db.add(protocol)
    _commit_or_raise_conflict(db)
    db.refresh(protocol)
    return protocol


@router.get("/", response_model=list[TaskProtocolResponse])
def list_protocols(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    is_active: bool | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[TaskProtocol]:
    query = db.query(TaskProtocol)
    if is_active is not None:
        query = query.filter(TaskProtocol.is_active.is_(is_active))
    return (
        query.order_by(TaskProtocol.created_at, TaskProtocol.id)
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/{protocol_id}", response_model=TaskProtocolResponse)
def get_protocol(
    protocol_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> TaskProtocol:
    protocol = db.query(TaskProtocol).filter(TaskProtocol.id == protocol_id).first()
    if protocol is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task protocol not found.",
        )
    return protocol


@router.patch("/{protocol_id}", response_model=TaskProtocolResponse)
def update_protocol(
    protocol_id: UUID,
    protocol_update: TaskProtocolUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN)),
) -> TaskProtocol:
    protocol = db.query(TaskProtocol).filter(TaskProtocol.id == protocol_id).first()
    if protocol is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task protocol not found.",
        )

    if protocol_update.is_active is None:
        return protocol

    protocol.is_active = protocol_update.is_active
    _commit_or_raise_conflict(db)
    db.refresh(protocol)
    return protocol
