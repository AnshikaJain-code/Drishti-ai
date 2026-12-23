import os
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app import models as _models
from app.database.base import Base
from app.extraction.mocks import (
    MockAudioObservationExtractor,
    MockAudioTranscriptionProvider,
    MockImageObservationProvider,
)
from app.extraction.schemas import (
    ExtractionModality,
    ExtractionRequest,
    ExtractionResponse,
    ExtractionUncertainty,
    ImageRegion,
    ObservationProposal,
    SourceReference,
)
from app.extraction.service import ExtractionService
from app.models.enums import (
    EvidenceType,
    ObservationReviewStatus,
    TaskStatus,
)
from app.models.evidence import Evidence
from app.models.evidence_relationship import EvidenceRelationship
from app.models.observation import Observation
from app.models.task import Task
from app.models.task_protocol import TaskProtocol
from app.storage.local import LocalEvidenceStorage


@pytest.fixture
def postgres_test_session() -> Iterator[Session]:
    test_url = make_url(os.environ["DATABASE_URL"])
    if test_url.database != "drishti_test":
        pytest.fail("Refusing to connect: test database is not drishti_test.")

    engine = create_engine(
        test_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 5},
    )
    try:
        connection = engine.connect()
    except SQLAlchemyError as error:
        engine.dispose()
        pytest.skip(
            "PostgreSQL test database is unavailable "
            f"({type(error).__name__})."
        )

    outer_transaction = None
    session = None
    try:
        current_database = connection.scalar(
            text("SELECT current_database()")
        )
        if current_database != "drishti_test":
            pytest.fail(
                "Refusing schema setup: connected database is not drishti_test."
            )

        outer_transaction = connection.get_transaction()
        if outer_transaction is None:
            raise RuntimeError(
                "The PostgreSQL identity check did not start a transaction."
            )

        schema_name = f"extraction_test_{uuid4().hex}"
        connection.execute(text(f'CREATE SCHEMA "{schema_name}"'))
        connection.execute(
            text(f'SET LOCAL search_path TO "{schema_name}"')
        )
        Base.metadata.create_all(connection)

        session = Session(
            bind=connection,
            join_transaction_mode="create_savepoint",
        )
        yield session
    finally:
        if session is not None:
            session.close()
        if (
            outer_transaction is not None
            and outer_transaction.is_active
        ):
            outer_transaction.rollback()
        connection.close()
        engine.dispose()


def seed_task_and_evidence(
    session: Session,
    evidence_types: list[EvidenceType],
) -> tuple[Task, list[Evidence]]:
    protocol = TaskProtocol(
        id=uuid4(),
        name=f"Persistence test {uuid4()}",
        version="1.0",
        protocol_data={},
    )
    task = Task(
        id=uuid4(),
        title="Verify extraction persistence",
        protocol_id=protocol.id,
        status=TaskStatus.IN_PROGRESS,
    )
    evidence_records = [
        Evidence(
            id=uuid4(),
            task_id=task.id,
            evidence_type=evidence_type,
            file_path=f"{uuid4().hex}.bin",
            mime_type=(
                "image/png"
                if evidence_type is EvidenceType.IMAGE
                else "audio/wav"
            ),
            evidence_metadata={},
        )
        for evidence_type in evidence_types
    ]
    session.add_all([protocol, task, *evidence_records])
    session.flush()
    return task, evidence_records


def make_service(session: Session, storage_root: Path) -> ExtractionService:
    return ExtractionService(
        db=session,
        storage=LocalEvidenceStorage(storage_root),
        audio_transcriber=MockAudioTranscriptionProvider(),
        audio_extractor=MockAudioObservationExtractor(),
        image_provider=MockImageObservationProvider(),
    )


def make_image_reference(evidence_id):
    return SourceReference(
        evidence_id=evidence_id,
        modality=ExtractionModality.IMAGE,
        image_region=ImageRegion(
            x=0.1,
            y=0.2,
            width=0.3,
            height=0.4,
        ),
    )


def make_audio_reference(evidence_id):
    return SourceReference(
        evidence_id=evidence_id,
        modality=ExtractionModality.AUDIO,
        audio_start_seconds=1.0,
        audio_end_seconds=2.5,
        supporting_excerpt="Valve inspected",
    )


def make_response(
    request: ExtractionRequest,
    proposal: ObservationProposal | None,
) -> ExtractionResponse:
    return ExtractionResponse(
        task_id=request.task_id,
        evidence_ids=request.evidence_ids,
        proposed_observations=[proposal] if proposal is not None else [],
    )


def test_persists_proposed_observation_and_image_provenance(
    postgres_test_session: Session,
    tmp_path: Path,
) -> None:
    session = postgres_test_session
    task, evidence_records = seed_task_and_evidence(
        session,
        [EvidenceType.IMAGE],
    )
    evidence = evidence_records[0]
    request = ExtractionRequest(
        task_id=task.id,
        evidence_ids=[evidence.id],
    )
    proposal = ObservationProposal(
        observation_type="visible_condition",
        extracted_value={"condition": "intact"},
        confidence=0.9,
        source_references=[make_image_reference(evidence.id)],
        explanation="The panel is visibly intact.",
        uncertainty_notes=["The rear side is not visible."],
    )

    persisted = make_service(session, tmp_path).persist_proposals(
        request,
        make_response(request, proposal),
    )

    assert len(persisted) == 1
    observation = session.get(Observation, persisted[0].id)
    assert observation is not None
    assert observation.review_status is ObservationReviewStatus.PROPOSED
    assert observation.extraction_source == "ai_extraction"
    assert observation.evidence_id == evidence.id
    assert observation.extraction_metadata == {
        "explanation": "The panel is visibly intact.",
        "uncertainty_notes": ["The rear side is not visible."],
        "source_modalities": ["image"],
    }

    relationship = (
        session.query(EvidenceRelationship)
        .filter_by(target_observation_id=observation.id)
        .one()
    )
    assert relationship.source_evidence_id == evidence.id
    assert relationship.relationship_type == "supports"
    assert relationship.relationship_metadata == {
        "modality": "image",
        "image_region": {
            "x": 0.1,
            "y": 0.2,
            "width": 0.3,
            "height": 0.4,
        },
    }


def test_persists_successful_modality_without_failed_provider_edges(
    postgres_test_session: Session,
    tmp_path: Path,
) -> None:
    session = postgres_test_session
    task, evidence_records = seed_task_and_evidence(
        session,
        [EvidenceType.IMAGE, EvidenceType.AUDIO],
    )
    image, audio = evidence_records
    request = ExtractionRequest(
        task_id=task.id,
        evidence_ids=[image.id, audio.id],
    )
    proposal = ObservationProposal(
        observation_type="visible_condition",
        extracted_value={"condition": "intact"},
        confidence=0.9,
        source_references=[make_image_reference(image.id)],
    )
    response = ExtractionResponse(
        task_id=task.id,
        evidence_ids=request.evidence_ids,
        proposed_observations=[proposal],
        uncertainties=[
            ExtractionUncertainty(
                code="provider_unavailable",
                message="Groq transcription service is unavailable.",
                source_evidence_ids=[audio.id],
            )
        ],
    )

    persisted = make_service(session, tmp_path).persist_proposals(
        request,
        response,
    )

    assert len(persisted) == 1
    assert session.query(Observation).count() == 1
    relationships = session.query(EvidenceRelationship).all()
    assert len(relationships) == 1
    assert relationships[0].source_evidence_id == image.id
    assert relationships[0].target_observation_id == persisted[0].id
    assert relationships[0].relationship_metadata["image_region"] == {
        "x": 0.1,
        "y": 0.2,
        "width": 0.3,
        "height": 0.4,
    }


def test_links_multiple_source_evidence_records_to_one_observation(
    postgres_test_session: Session,
    tmp_path: Path,
) -> None:
    session = postgres_test_session
    task, evidence_records = seed_task_and_evidence(
        session,
        [EvidenceType.IMAGE, EvidenceType.AUDIO],
    )
    image, audio = evidence_records
    request = ExtractionRequest(
        task_id=task.id,
        evidence_ids=[image.id, audio.id],
    )
    proposal = ObservationProposal(
        observation_type="inspection_result",
        extracted_value={"result": "confirmed"},
        source_references=[
            make_image_reference(image.id),
            make_audio_reference(audio.id),
        ],
    )

    persisted = make_service(session, tmp_path).persist_proposals(
        request,
        make_response(request, proposal),
    )

    assert len(persisted) == 1
    observation = session.get(Observation, persisted[0].id)
    assert observation is not None
    assert observation.evidence_id is None

    relationships = (
        session.query(EvidenceRelationship)
        .filter_by(target_observation_id=observation.id)
        .all()
    )
    assert {relationship.source_evidence_id for relationship in relationships} == {
        image.id,
        audio.id,
    }
    metadata_by_evidence = {
        relationship.source_evidence_id: relationship.relationship_metadata
        for relationship in relationships
    }
    assert metadata_by_evidence[image.id] == {
        "modality": "image",
        "image_region": {
            "x": 0.1,
            "y": 0.2,
            "width": 0.3,
            "height": 0.4,
        },
    }
    assert metadata_by_evidence[audio.id] == {
        "modality": "audio",
        "audio_start_seconds": 1.0,
        "audio_end_seconds": 2.5,
        "supporting_excerpt": "Valve inspected",
    }


def test_rejects_provenance_outside_the_extraction_request(
    postgres_test_session: Session,
    tmp_path: Path,
) -> None:
    session = postgres_test_session
    task, evidence_records = seed_task_and_evidence(
        session,
        [EvidenceType.IMAGE, EvidenceType.IMAGE],
    )
    requested_evidence, unrelated_evidence = evidence_records
    request = ExtractionRequest(
        task_id=task.id,
        evidence_ids=[requested_evidence.id],
    )
    proposal = ObservationProposal(
        observation_type="visible_condition",
        extracted_value={"condition": "intact"},
        source_references=[make_image_reference(unrelated_evidence.id)],
    )
    response = ExtractionResponse.model_construct(
        task_id=task.id,
        evidence_ids=[requested_evidence.id],
        proposed_observations=[proposal],
        audio_transcription=None,
        visual_extraction=None,
        uncertainties=[],
    )

    with pytest.raises(
        ValueError,
        match="outside the extraction request",
    ):
        make_service(session, tmp_path).persist_proposals(request, response)

    assert session.query(Observation).count() == 0
    assert session.query(EvidenceRelationship).count() == 0


def test_rolls_back_observation_when_relationship_insert_fails(
    postgres_test_session: Session,
    tmp_path: Path,
) -> None:
    session = postgres_test_session
    task, evidence_records = seed_task_and_evidence(
        session,
        [EvidenceType.IMAGE],
    )
    evidence = evidence_records[0]
    request = ExtractionRequest(
        task_id=task.id,
        evidence_ids=[evidence.id],
    )
    proposal = ObservationProposal(
        observation_type="visible_condition",
        extracted_value={"condition": "intact"},
        source_references=[make_image_reference(evidence.id)],
    )

    schema_name = session.scalar(text("SELECT current_schema()"))
    assert schema_name.startswith("extraction_test_")
    session.execute(
        text(
            f'ALTER TABLE "{schema_name}"."evidence_relationships" '
            "ADD CONSTRAINT ck_test_reject_supports "
            "CHECK (relationship_type <> 'supports')"
        )
    )
    session.commit()

    with pytest.raises(IntegrityError):
        make_service(session, tmp_path).persist_proposals(
            request,
            make_response(request, proposal),
        )

    assert session.query(Observation).count() == 0
    assert session.query(EvidenceRelationship).count() == 0


def test_empty_proposals_create_no_observation_or_relationship_records(
    postgres_test_session: Session,
    tmp_path: Path,
) -> None:
    session = postgres_test_session
    task, evidence_records = seed_task_and_evidence(
        session,
        [EvidenceType.IMAGE],
    )
    evidence = evidence_records[0]
    request = ExtractionRequest(
        task_id=task.id,
        evidence_ids=[evidence.id],
    )

    persisted = make_service(session, tmp_path).persist_proposals(
        request,
        make_response(request, None),
    )

    assert persisted == []
    assert session.query(Observation).count() == 0
    assert session.query(EvidenceRelationship).count() == 0
