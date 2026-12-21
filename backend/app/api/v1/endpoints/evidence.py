import logging
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    UploadFile,
    status,
)

from fastapi.responses import StreamingResponse
from pydantic import AwareDatetime
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import (
    get_current_user,
    get_task_for_user,
    require_roles,
    review_visible_statuses,
)
from app.database.session import get_db
from app.models.enums import EvidenceType, UserRole
from app.models.evidence import Evidence
from app.models.task import Task
from app.models.user import User
from app.schemas.evidence import EvidenceResponse, EvidenceUpdate
from app.storage.local import (
    EvidenceStorageError,
    EvidenceTooLargeError,
    EvidenceValidationError,
    LocalEvidenceStorage,
)

router = APIRouter(prefix="/evidence", tags=["evidence"])
logger = logging.getLogger(__name__)
ACCESS_DESCRIPTION = (
    "Requires a bearer token. Workers are limited to evidence for their own "
    "tasks; experts can access review-stage tasks; administrators can access "
    "all tasks."
)


def get_evidence_storage() -> LocalEvidenceStorage:
    return LocalEvidenceStorage()


def _remove_uploaded_file(
    storage: LocalEvidenceStorage,
    reference: str,
) -> None:
    try:
        storage.remove(reference)
    except EvidenceStorageError as error:
        logger.error(
            "Could not remove stored evidence after database failure (%s).",
            type(error).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=(
                "Evidence database persistence failed and stored-file "
                "cleanup also failed."
            ),
        ) from error


def _close_upload_file(file: UploadFile) -> None:
    try:
        file.file.close()
    except OSError as error:
        logger.error(
            "Could not close the uploaded evidence file (%s).",
            type(error).__name__,
        )


@router.post(
    "/upload/{task_id}",
    response_model=EvidenceResponse,
    status_code=status.HTTP_201_CREATED,
    description=ACCESS_DESCRIPTION,
)
def upload_evidence(
    task_id: UUID,
    evidence_type: EvidenceType = Form(...),
    file: UploadFile = File(...),
    captured_at: AwareDatetime | None = Form(default=None),
    db: Session = Depends(get_db),
    storage: LocalEvidenceStorage = Depends(get_evidence_storage),
    current_user: User = Depends(
        require_roles(UserRole.WORKER, UserRole.ADMIN)
    ),
) -> Evidence:
    try:
        task = get_task_for_user(task_id, current_user, db)

        try:
            stored_file = storage.store(
                file.file,
                original_filename=file.filename,
                mime_type=file.content_type,
                evidence_type=evidence_type,
            )
        except EvidenceTooLargeError as error:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=str(error),
            ) from error
        except EvidenceValidationError as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(error),
            ) from error
        except EvidenceStorageError as error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Evidence file could not be stored.",
            ) from error

        evidence = Evidence(
            task_id=task.id,
            evidence_type=evidence_type,
            file_path=stored_file.reference,
            original_filename=stored_file.original_filename,
            mime_type=stored_file.mime_type,
            captured_at=captured_at,
            evidence_metadata={
                "storage_backend": "local",
                "file_size": stored_file.file_size,
                "sha256": stored_file.sha256,
            },
        )

        try:
            db.add(evidence)
            db.commit()
        except IntegrityError as error:
            db.rollback()
            _remove_uploaded_file(storage, stored_file.reference)
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Evidence could not be associated with the task.",
            ) from error
        except SQLAlchemyError as error:
            db.rollback()
            _remove_uploaded_file(storage, stored_file.reference)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Evidence metadata could not be saved.",
            ) from error

        db.refresh(evidence)
        return evidence
    finally:
        _close_upload_file(file)


@router.get(
    "/",
    response_model=list[EvidenceResponse],
    description=ACCESS_DESCRIPTION,
)
def list_evidence(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=100),
    task_id: UUID | None = None,
    evidence_type: EvidenceType | None = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Evidence]:
    if task_id is not None:
        get_task_for_user(task_id, current_user, db)

    query = db.query(Evidence).join(Task, Evidence.task_id == Task.id)
    if current_user.role is UserRole.WORKER:
        query = query.filter(Task.assigned_worker_id == current_user.id)
    elif current_user.role is UserRole.EXPERT:
        query = query.filter(Task.status.in_(review_visible_statuses()))
    if task_id is not None:
        query = query.filter(Evidence.task_id == task_id)
    if evidence_type is not None:
        query = query.filter(Evidence.evidence_type == evidence_type)
    return (
        query.order_by(Evidence.created_at, Evidence.id)
        .offset(skip)
        .limit(limit)
        .all()
    )


@router.get(
    "/{evidence_id}",
    response_model=EvidenceResponse,
    description=ACCESS_DESCRIPTION,
)
def get_evidence(
    evidence_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Evidence:
    evidence = db.query(Evidence).filter(Evidence.id == evidence_id).first()
    if evidence is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence not found.",
        )
    get_task_for_user(evidence.task_id, current_user, db)
    return evidence


@router.get(
    "/{evidence_id}/content",
    description=ACCESS_DESCRIPTION,
)
def get_evidence_content(
    evidence_id: UUID,
    db: Session = Depends(get_db),
    storage: LocalEvidenceStorage = Depends(get_evidence_storage),
    current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    evidence = (
        db.query(Evidence)
        .filter(Evidence.id == evidence_id)
        .first()
    )

    if evidence is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence not found.",
        )

    get_task_for_user(evidence.task_id, current_user, db)

    try:
        with storage.open(evidence.file_path) as source:
            content = source.read()
    except EvidenceStorageError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence content is unavailable.",
        ) from error

    return StreamingResponse(
        iter([content]),
        media_type=evidence.mime_type,
        headers={
            "Content-Length": str(len(content)),
            "Content-Disposition": "inline",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.patch(
    "/{evidence_id}",
    response_model=EvidenceResponse,
    description=ACCESS_DESCRIPTION,
)
def update_evidence(
    evidence_id: UUID,
    evidence_update: EvidenceUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.WORKER, UserRole.ADMIN)
    ),
) -> Evidence:
    evidence = db.query(Evidence).filter(Evidence.id == evidence_id).first()
    if evidence is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Evidence not found.",
        )
    get_task_for_user(evidence.task_id, current_user, db)

    changes = evidence_update.model_dump(exclude_unset=True)
    if "evidence_type" in changes:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Evidence type is immutable.",
        )
    if not changes:
        return evidence

    for field_name, value in changes.items():
        setattr(evidence, field_name, value)

    try:
        db.commit()
    except SQLAlchemyError as error:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Evidence metadata could not be updated.",
        ) from error

    db.refresh(evidence)
    return evidence