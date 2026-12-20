from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.session import get_db
from app.models.enums import TaskStatus, UserRole
from app.models.evidence import Evidence
from app.models.task import Task
from app.models.task_protocol import TaskProtocol
from app.models.user import User
from app.schemas.task import TaskCreate, TaskResponse, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["tasks"])

VALID_STATUS_TRANSITIONS = {
    TaskStatus.PENDING: TaskStatus.IN_PROGRESS,
    TaskStatus.IN_PROGRESS: TaskStatus.SUBMITTED,
    TaskStatus.SUBMITTED: TaskStatus.UNDER_REVIEW,
    TaskStatus.UNDER_REVIEW: TaskStatus.COMPLETED,
}


def _get_protocol_or_raise(
    db: Session,
    protocol_id: UUID,
) -> TaskProtocol:
    protocol = (
        db.query(TaskProtocol)
        .filter(TaskProtocol.id == protocol_id)
        .first()
    )
    if protocol is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task protocol not found.",
        )
    if not protocol.is_active:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Inactive protocols cannot be assigned to tasks.",
        )
    return protocol


def _validate_worker_assignment(
    db: Session,
    worker_id: UUID | None,
) -> None:
    if worker_id is None:
        return

    worker = db.query(User).filter(User.id == worker_id).first()
    if worker is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Assigned worker not found.",
        )
    if worker.role is not UserRole.WORKER:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only users with the worker role can be assigned to tasks.",
        )


def _commit_or_raise_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Task changes conflict with existing database records.",
        ) from error


@router.post(
    "/",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_task(
    task_data: TaskCreate,
    db: Session = Depends(get_db),
) -> Task:
    _get_protocol_or_raise(db, task_data.protocol_id)
    _validate_worker_assignment(db, task_data.assigned_worker_id)

    task = Task(
        title=task_data.title,
        description=task_data.description,
        assigned_worker_id=task_data.assigned_worker_id,
        protocol_id=task_data.protocol_id,
        status=TaskStatus.PENDING,
    )
    db.add(task)
    _commit_or_raise_conflict(db)
    db.refresh(task)
    return task


@router.get("/", response_model=list[TaskResponse])
def list_tasks(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    task_status: TaskStatus | None = Query(default=None, alias="status"),
    assigned_worker_id: UUID | None = None,
    protocol_id: UUID | None = None,
    db: Session = Depends(get_db),
) -> list[Task]:
    query = db.query(Task)
    if task_status is not None:
        query = query.filter(Task.status == task_status)
    if assigned_worker_id is not None:
        query = query.filter(Task.assigned_worker_id == assigned_worker_id)
    if protocol_id is not None:
        query = query.filter(Task.protocol_id == protocol_id)
    return (
        query.order_by(Task.created_at, Task.id)
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(task_id: UUID, db: Session = Depends(get_db)) -> Task:
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found.",
        )
    return task


@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: UUID,
    task_update: TaskUpdate,
    db: Session = Depends(get_db),
) -> Task:
    task = db.query(Task).filter(Task.id == task_id).first()
    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found.",
        )

    changes = task_update.model_dump(exclude_unset=True)

    if "assigned_worker_id" in changes:
        _validate_worker_assignment(db, changes["assigned_worker_id"])

    if "protocol_id" in changes and changes["protocol_id"] != task.protocol_id:
        _get_protocol_or_raise(db, changes["protocol_id"])
        existing_evidence = (
            db.query(Evidence)
            .filter(Evidence.task_id == task.id)
            .first()
        )
        if existing_evidence is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="A task with evidence cannot be reassigned to another protocol.",
            )

    if "status" in changes:
        next_status = changes["status"]
        if VALID_STATUS_TRANSITIONS.get(task.status) is not next_status:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    f"Task status cannot transition from "
                    f"{task.status.value} to {next_status.value}."
                ),
            )

    if not changes:
        return task

    for field_name, value in changes.items():
        setattr(task, field_name, value)

    _commit_or_raise_conflict(db)
    db.refresh(task)
    return task
