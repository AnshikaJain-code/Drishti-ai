from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_user,
    get_task_for_user,
    require_roles,
    review_visible_statuses,
)
from app.database.session import get_db
from app.evidence_graph.service import get_task_evidence_graph
from app.models.enums import ReviewDecision, TaskStatus, UserRole
from app.models.evidence import Evidence
from app.models.review import Review
from app.models.task import Task
from app.models.task_protocol import TaskProtocol
from app.models.user import User
from app.schemas.evidence_graph import TaskEvidenceGraphResponse
from app.schemas.review import ReviewResponse, ReviewSubmission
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
    if worker is None or not worker.is_active:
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
    current_user: User = Depends(
        require_roles(UserRole.WORKER, UserRole.ADMIN)
    ),
) -> Task:
    _get_protocol_or_raise(db, task_data.protocol_id)
    assigned_worker_id = task_data.assigned_worker_id
    if current_user.role is UserRole.WORKER:
        if assigned_worker_id not in {None, current_user.id}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Workers can create tasks only for themselves.",
            )
        assigned_worker_id = current_user.id
    else:
        _validate_worker_assignment(db, assigned_worker_id)

    task = Task(
        title=task_data.title,
        description=task_data.description,
        assigned_worker_id=assigned_worker_id,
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
    current_user: User = Depends(get_current_user),
) -> list[Task]:
    query = db.query(Task)
    if current_user.role is UserRole.WORKER:
        if assigned_worker_id not in {None, current_user.id}:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Workers can list only their own tasks.",
            )
        query = query.filter(Task.assigned_worker_id == current_user.id)
    elif current_user.role is UserRole.EXPERT:
        query = query.filter(Task.status.in_(review_visible_statuses()))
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
def get_task(
    task_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    return get_task_for_user(task_id, current_user, db)


@router.get(
    "/{task_id}/evidence-graph",
    response_model=TaskEvidenceGraphResponse,
)
def get_task_graph(
    task_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> TaskEvidenceGraphResponse:
    get_task_for_user(task_id, current_user, db)
    return get_task_evidence_graph(db, task_id)


@router.patch("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: UUID,
    task_update: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Task:
    task = get_task_for_user(task_id, current_user, db)

    changes = task_update.model_dump(exclude_unset=True)
    if current_user.role is UserRole.WORKER:
        if (
            "assigned_worker_id" in changes
            and changes["assigned_worker_id"] != current_user.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Workers cannot reassign tasks.",
            )
        if "status" in changes and changes["status"] not in {
            TaskStatus.IN_PROGRESS,
            TaskStatus.SUBMITTED,
        }:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Workers cannot advance tasks into expert review.",
            )
    elif current_user.role is UserRole.EXPERT and set(changes) - {"status"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Experts may update task status only through review.",
        )

    if (
        current_user.role is UserRole.EXPERT
        and changes.get("status")
        not in {TaskStatus.UNDER_REVIEW, TaskStatus.COMPLETED, None}
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Experts may only advance tasks through review.",
        )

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
        if next_status is TaskStatus.COMPLETED:
            approved_review = (
                db.query(Review)
                .filter(
                    Review.task_id == task.id,
                    Review.decision
                    == ReviewDecision.APPROVED_FOR_NEXT_STEP,
                )
                .order_by(Review.reviewed_at.desc(), Review.id.desc())
                .first()
            )
            if approved_review is None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="A task requires an approved expert review before completion.",
                )

    if not changes:
        return task

    for field_name, value in changes.items():
        setattr(task, field_name, value)

    _commit_or_raise_conflict(db)
    db.refresh(task)
    return task


@router.post(
    "/{task_id}/reviews",
    response_model=ReviewResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_task_review(
    task_id: UUID,
    review_data: ReviewSubmission,
    db: Session = Depends(get_db),
    expert: User = Depends(require_roles(UserRole.EXPERT)),
) -> Review:
    task = get_task_for_user(task_id, expert, db)
    if task.status is not TaskStatus.UNDER_REVIEW:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only tasks under review can receive an expert review.",
        )

    review = Review(
        task_id=task.id,
        expert_id=expert.id,
        decision=review_data.decision,
        comments=review_data.comments,
    )
    db.add(review)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The expert review conflicts with existing records.",
        ) from error
    except SQLAlchemyError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The expert review could not be saved.",
        ) from error
    db.refresh(review)
    return review


@router.get("/{task_id}/reviews", response_model=list[ReviewResponse])
def list_task_reviews(
    task_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Review]:
    task = get_task_for_user(task_id, current_user, db)
    return (
        db.query(Review)
        .filter(Review.task_id == task.id)
        .order_by(Review.reviewed_at, Review.id)
        .all()
    )
