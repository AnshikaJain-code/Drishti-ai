import logging
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.dependencies import get_task_for_user, require_roles
from app.database.session import get_db
from app.extraction.providers.gemini_image import (
    GeminiImageObservationProvider,
)
from app.extraction.providers.groq_audio import GroqAudioTranscriptionProvider
from app.extraction.providers.groq_observations import (
    GroqAudioObservationExtractor,
)
from app.extraction.schemas import ExtractionRequest, ExtractionResponse
from app.extraction.service import (
    ExtractionEvidenceNotFoundError,
    ExtractionRequestError,
    ExtractionService,
)
from app.models.enums import UserRole
from app.models.user import User
from app.storage.local import EvidenceStorageError, LocalEvidenceStorage

router = APIRouter(prefix="/tasks", tags=["extraction"])
logger = logging.getLogger(__name__)


def get_extraction_service(
    db: Session = Depends(get_db),
) -> ExtractionService:
    return ExtractionService(
        db=db,
        storage=LocalEvidenceStorage(),
        audio_transcriber=GroqAudioTranscriptionProvider(),
        audio_extractor=GroqAudioObservationExtractor(),
        image_provider=GeminiImageObservationProvider(),
    )


@router.post(
    "/{task_id}/extract",
    response_model=ExtractionResponse,
)
def extract_task_evidence(
    task_id: UUID,
    extraction_data: ExtractionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.WORKER, UserRole.ADMIN)
    ),
    extraction_service: ExtractionService = Depends(get_extraction_service),
) -> ExtractionResponse:
    get_task_for_user(task_id, current_user, db)
    request = ExtractionRequest(
        task_id=task_id,
        evidence_ids=extraction_data.evidence_ids,
    )

    try:
        response = extraction_service.extract(request)
    except ExtractionEvidenceNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="One or more evidence records were not found for this task.",
        ) from error
    except ExtractionRequestError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(error),
        ) from error
    except EvidenceStorageError as error:
        logger.warning(
            "Evidence storage failed during extraction (%s).",
            type(error).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Evidence could not be accessed for extraction.",
        ) from error
    except SQLAlchemyError as error:
        db.rollback()
        logger.error(
            "Database access failed during extraction (%s).",
            type(error).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Extraction could not be completed.",
        ) from error
    except Exception as error:
        logger.error(
            "Extraction provider failed (%s).",
            type(error).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="An extraction provider could not process the evidence.",
        ) from error

    try:
        extraction_service.persist_proposals(request, response)
    except SQLAlchemyError as error:
        db.rollback()
        logger.error(
            "Extraction results could not be persisted (%s).",
            type(error).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Extraction results could not be saved.",
        ) from error
    except Exception as error:
        db.rollback()
        logger.error(
            "Extraction results could not be persisted (%s).",
            type(error).__name__,
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Extraction results could not be saved.",
        ) from error

    return response
