
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from uuid import uuid4
from unittest.mock import MagicMock

import pytest

from app.extraction.mocks import (
    MockAudioObservationExtractor,
    MockAudioTranscriptionProvider,
    MockImageObservationProvider,
)
from app.extraction.schemas import (
    AudioTranscriptionResult,
    AudioTranscriptionSegment,
    ExtractionModality,
    ExtractionRequest,
    ExtractionResponse,
    ExtractionUncertainty,
    ExtractionUncertaintyCode,
    ImageRegion,
    ObservationProposal,
    SourceReference,
    VisualExtractionResult,
)
from app.extraction.service import (
    ExtractionEvidenceNotFoundError,
    ExtractionRequestError,
    ExtractionService,
)
from app.models.enums import EvidenceType
from app.models.evidence import Evidence
from app.models.evidence_relationship import EvidenceRelationship
from app.models.observation import Observation
from app.storage.local import LocalEvidenceStorage


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


@pytest.fixture
def storage(tmp_path: Path) -> LocalEvidenceStorage:
    return LocalEvidenceStorage(tmp_path)


@pytest.fixture
def db():
    session = MagicMock()
    query = session.query.return_value
    query.filter.return_value = query
    query.all.return_value = []
    return session


def make_evidence(
    storage: LocalEvidenceStorage,
    task_id,
    evidence_type: EvidenceType,
) -> Evidence:
    if evidence_type == EvidenceType.AUDIO:
        filename = "recording.wav"
        mime_type = "audio/wav"
        content = b"RIFF\x04\x00\x00\x00WAVEdata"
    elif evidence_type == EvidenceType.IMAGE:
        filename = "photo.png"
        mime_type = "image/png"
        content = PNG_SIGNATURE + b"image-data"
    elif evidence_type == EvidenceType.VIDEO:
        filename = "clip.mp4"
        mime_type = "video/mp4"
        content = b"\x00\x00\x00\x18ftypisom\x00\x00\x02\x00isomiso2"
    else:
        raise ValueError("Unsupported test evidence type.")

    stored = storage.store(
        BytesIO(content),
        original_filename=filename,
        mime_type=mime_type,
        evidence_type=evidence_type,
    )

    return Evidence(
        id=uuid4(),
        task_id=task_id,
        evidence_type=evidence_type,
        file_path=stored.reference,
        original_filename=filename,
        mime_type=mime_type,
        created_at=datetime.now(timezone.utc),
    )


def make_audio_proposal(evidence_id):
    return ObservationProposal(
        observation_type="worker_statement",
        extracted_value={"value": "Valve inspected"},
        confidence=0.95,
        source_references=[
            SourceReference(
                evidence_id=evidence_id,
                modality=ExtractionModality.AUDIO,
                audio_start_seconds=0.0,
                audio_end_seconds=2.5,
                supporting_excerpt="Valve inspected",
            )
        ],
    )


def make_image_proposal(evidence_id):
    return ObservationProposal(
        observation_type="visible_condition",
        extracted_value={"value": "Valve visible"},
        confidence=0.90,
        source_references=[
            SourceReference(
                evidence_id=evidence_id,
                modality=ExtractionModality.IMAGE,
                image_region=ImageRegion(
                    x=0.1,
                    y=0.1,
                    width=0.5,
                    height=0.5,
                ),
            )
        ],
    )


def configure_query(db, records):
    query = db.query.return_value
    query.filter.return_value = query
    query.all.return_value = records


def make_service(
    db,
    storage,
    audio_transcriber=None,
    audio_extractor=None,
    image_provider=None,
):
    return ExtractionService(
        db=db,
        storage=storage,
        audio_transcriber=(
            audio_transcriber or MockAudioTranscriptionProvider()
        ),
        audio_extractor=(
            audio_extractor or MockAudioObservationExtractor()
        ),
        image_provider=image_provider or MockImageObservationProvider(),
    )


def test_audio_only_extraction(db, storage):
    task_id = uuid4()
    evidence = make_evidence(storage, task_id, EvidenceType.AUDIO)

    transcription = AudioTranscriptionResult(
        source_evidence_id=evidence.id,
        transcript="Valve inspected",
        segments=[
            AudioTranscriptionSegment(
                start_seconds=0.0,
                end_seconds=2.5,
                text="Valve inspected",
            )
        ],
    )

    transcriber = MockAudioTranscriptionProvider(transcription)
    extractor = MockAudioObservationExtractor(
        [make_audio_proposal(evidence.id)]
    )

    configure_query(db, [evidence])

    service = make_service(
        db,
        storage,
        audio_transcriber=transcriber,
        audio_extractor=extractor,
    )

    result = service.extract(
        ExtractionRequest(
            task_id=task_id,
            evidence_ids=[evidence.id],
        )
    )

    assert result.task_id == task_id
    assert result.audio_transcription is not None
    assert result.visual_extraction is None
    assert len(result.proposed_observations) == 1
    assert result.proposed_observations[0].review_status == "proposed"
    assert transcriber.call_count == 1
    assert extractor.call_count == 1


def test_image_only_extraction(db, storage):
    task_id = uuid4()
    evidence = make_evidence(storage, task_id, EvidenceType.IMAGE)

    visual_result = VisualExtractionResult(
        source_evidence_id=evidence.id,
        observations=[make_image_proposal(evidence.id)],
    )

    image_provider = MockImageObservationProvider(visual_result)

    configure_query(db, [evidence])

    service = make_service(
        db,
        storage,
        image_provider=image_provider,
    )

    result = service.extract(
        ExtractionRequest(
            task_id=task_id,
            evidence_ids=[evidence.id],
        )
    )

    assert result.audio_transcription is None
    assert result.visual_extraction is not None
    assert len(result.proposed_observations) == 1
    assert result.proposed_observations[0].review_status == "proposed"
    assert image_provider.call_count == 1


def test_combined_audio_and_image_extraction(db, storage):
    task_id = uuid4()

    audio = make_evidence(storage, task_id, EvidenceType.AUDIO)
    image = make_evidence(storage, task_id, EvidenceType.IMAGE)

    transcription = AudioTranscriptionResult(
        source_evidence_id=audio.id,
        transcript="Valve inspected",
        segments=[
            AudioTranscriptionSegment(
                start_seconds=0.0,
                end_seconds=2.5,
                text="Valve inspected",
            )
        ],
    )

    visual_result = VisualExtractionResult(
        source_evidence_id=image.id,
        observations=[make_image_proposal(image.id)],
    )

    transcriber = MockAudioTranscriptionProvider(transcription)
    extractor = MockAudioObservationExtractor(
        [make_audio_proposal(audio.id)]
    )
    image_provider = MockImageObservationProvider(visual_result)

    configure_query(db, [audio, image])

    service = make_service(
        db,
        storage,
        audio_transcriber=transcriber,
        audio_extractor=extractor,
        image_provider=image_provider,
    )

    result = service.extract(
        ExtractionRequest(
            task_id=task_id,
            evidence_ids=[audio.id, image.id],
        )
    )

    assert len(result.proposed_observations) == 2
    assert result.audio_transcription is not None
    assert result.visual_extraction is not None
    assert transcriber.call_count == 1
    assert extractor.call_count == 1
    assert image_provider.call_count == 1


def test_audio_results_are_preserved_when_image_provider_is_unavailable(
    db, storage
):
    task_id = uuid4()
    audio = make_evidence(storage, task_id, EvidenceType.AUDIO)
    image = make_evidence(storage, task_id, EvidenceType.IMAGE)
    transcription = AudioTranscriptionResult(
        source_evidence_id=audio.id,
        transcript="Valve inspected",
        segments=[
            AudioTranscriptionSegment(
                start_seconds=0.0,
                end_seconds=2.5,
                text="Valve inspected",
            )
        ],
    )
    image_result = VisualExtractionResult(
        source_evidence_id=image.id,
        uncertainties=[
            ExtractionUncertainty(
                code=ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE,
                message="Gemini image extraction service is unavailable.",
                source_evidence_ids=[image.id],
            )
        ],
    )
    configure_query(db, [audio, image])

    result = make_service(
        db,
        storage,
        audio_transcriber=MockAudioTranscriptionProvider(transcription),
        audio_extractor=MockAudioObservationExtractor(
            [make_audio_proposal(audio.id)]
        ),
        image_provider=MockImageObservationProvider(image_result),
    ).extract(
        ExtractionRequest(
            task_id=task_id,
            evidence_ids=[audio.id, image.id],
        )
    )

    assert result.audio_transcription is not None
    assert result.audio_transcription.transcript == "Valve inspected"
    assert [item.observation_type for item in result.proposed_observations] == [
        "worker_statement"
    ]
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE
    )
    assert result.uncertainties[0].source_evidence_ids == [image.id]


def test_image_results_are_preserved_when_audio_provider_is_unavailable(
    db, storage
):
    task_id = uuid4()
    audio = make_evidence(storage, task_id, EvidenceType.AUDIO)
    image = make_evidence(storage, task_id, EvidenceType.IMAGE)
    transcription = AudioTranscriptionResult(
        source_evidence_id=audio.id,
        transcript="",
        uncertainties=[
            ExtractionUncertainty(
                code=ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE,
                message="Groq transcription service is unavailable.",
                source_evidence_ids=[audio.id],
            )
        ],
    )
    visual_result = VisualExtractionResult(
        source_evidence_id=image.id,
        observations=[make_image_proposal(image.id)],
    )
    configure_query(db, [audio, image])

    result = make_service(
        db,
        storage,
        audio_transcriber=MockAudioTranscriptionProvider(transcription),
        image_provider=MockImageObservationProvider(visual_result),
    ).extract(
        ExtractionRequest(
            task_id=task_id,
            evidence_ids=[audio.id, image.id],
        )
    )

    assert result.audio_transcription is not None
    assert result.audio_transcription.transcript == ""
    assert [item.observation_type for item in result.proposed_observations] == [
        "visible_condition"
    ]
    assert result.uncertainties[0].source_evidence_ids == [audio.id]


def test_uncertainties_from_both_failed_providers_are_preserved(db, storage):
    task_id = uuid4()
    audio = make_evidence(storage, task_id, EvidenceType.AUDIO)
    image = make_evidence(storage, task_id, EvidenceType.IMAGE)
    transcription = AudioTranscriptionResult(
        source_evidence_id=audio.id,
        transcript="",
        uncertainties=[
            ExtractionUncertainty(
                code=ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE,
                message="Groq transcription service is unavailable.",
                source_evidence_ids=[audio.id],
            )
        ],
    )
    visual_result = VisualExtractionResult(
        source_evidence_id=image.id,
        uncertainties=[
            ExtractionUncertainty(
                code=ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE,
                message="Gemini image extraction service is unavailable.",
                source_evidence_ids=[image.id],
            )
        ],
    )
    configure_query(db, [audio, image])

    result = make_service(
        db,
        storage,
        audio_transcriber=MockAudioTranscriptionProvider(transcription),
        image_provider=MockImageObservationProvider(visual_result),
    ).extract(
        ExtractionRequest(
            task_id=task_id,
            evidence_ids=[audio.id, image.id],
        )
    )

    assert result.proposed_observations == []
    assert {
        evidence_id
        for uncertainty in result.uncertainties
        for evidence_id in uncertainty.source_evidence_ids
    } == {audio.id, image.id}


def test_persists_only_successful_modality_after_partial_failure(db, storage):
    task_id = uuid4()
    audio = make_evidence(storage, task_id, EvidenceType.AUDIO)
    image = make_evidence(storage, task_id, EvidenceType.IMAGE)
    request = ExtractionRequest(
        task_id=task_id,
        evidence_ids=[audio.id, image.id],
    )
    response = ExtractionResponse(
        task_id=task_id,
        evidence_ids=request.evidence_ids,
        proposed_observations=[make_image_proposal(image.id)],
        uncertainties=[
            ExtractionUncertainty(
                code=ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE,
                message="Groq transcription service is unavailable.",
                source_evidence_ids=[audio.id],
            )
        ],
    )
    configure_query(db, [audio, image])

    persisted = make_service(db, storage).persist_proposals(request, response)

    assert len(persisted) == 1
    observation_batch = db.add_all.call_args_list[0].args[0]
    relationship_batch = db.add_all.call_args_list[1].args[0]
    assert len(observation_batch) == 1
    assert isinstance(observation_batch[0], Observation)
    assert len(relationship_batch) == 1
    assert isinstance(relationship_batch[0], EvidenceRelationship)
    assert relationship_batch[0].source_evidence_id == image.id
    assert relationship_batch[0].target_observation_id == persisted[0].id
    assert relationship_batch[0].relationship_metadata["image_region"] == {
        "x": 0.1,
        "y": 0.1,
        "width": 0.5,
        "height": 0.5,
    }
    db.commit.assert_called_once()
    db.rollback.assert_not_called()


def test_repeated_persistence_calls_create_distinct_history_records(
    db, storage
):
    task_id = uuid4()
    image = make_evidence(storage, task_id, EvidenceType.IMAGE)
    request = ExtractionRequest(
        task_id=task_id,
        evidence_ids=[image.id],
    )
    response = ExtractionResponse(
        task_id=task_id,
        evidence_ids=request.evidence_ids,
        proposed_observations=[make_image_proposal(image.id)],
    )
    configure_query(db, [image])
    service = make_service(db, storage)

    first = service.persist_proposals(request, response)
    second = service.persist_proposals(request, response)

    observation_ids = {first[0].id, second[0].id}
    relationship_objects = {
        id(db.add_all.call_args_list[1].args[0][0]),
        id(db.add_all.call_args_list[3].args[0][0]),
    }
    assert len(observation_ids) == 2
    assert len(relationship_objects) == 2
    assert db.commit.call_count == 2


def test_evidence_from_another_task_is_not_found(db, storage):
    task_id = uuid4()
    another_task_id = uuid4()

    evidence = make_evidence(
        storage,
        another_task_id,
        EvidenceType.IMAGE,
    )

    configure_query(db, [])

    service = make_service(db, storage)

    with pytest.raises(ExtractionEvidenceNotFoundError):
        service.extract(
            ExtractionRequest(
                task_id=task_id,
                evidence_ids=[evidence.id],
            )
        )


def test_unsupported_evidence_type_is_rejected(db, storage):
    task_id = uuid4()
    evidence = make_evidence(storage, task_id, EvidenceType.VIDEO)

    configure_query(db, [evidence])

    service = make_service(db, storage)

    with pytest.raises(ExtractionRequestError):
        service.extract(
            ExtractionRequest(
                task_id=task_id,
                evidence_ids=[evidence.id],
            )
        )


def test_transcription_uncertainties_are_preserved(db, storage):
    task_id = uuid4()
    evidence = make_evidence(storage, task_id, EvidenceType.AUDIO)

    transcription = AudioTranscriptionResult(
        source_evidence_id=evidence.id,
        transcript="Valve inspected",
        segments=[
            AudioTranscriptionSegment(
                start_seconds=0.0,
                end_seconds=2.5,
                text="Valve inspected",
            )
        ],
        uncertainties=[
            ExtractionUncertainty(
                code=ExtractionUncertaintyCode.LOW_CONFIDENCE,
                message="Audio quality was limited.",
                source_evidence_ids=[evidence.id],
            )
        ],
    )

    configure_query(db, [evidence])

    service = make_service(
        db,
        storage,
        audio_transcriber=MockAudioTranscriptionProvider(transcription),
        audio_extractor=MockAudioObservationExtractor(
            [make_audio_proposal(evidence.id)]
        ),
    )

    result = service.extract(
        ExtractionRequest(
            task_id=task_id,
            evidence_ids=[evidence.id],
        )
    )

    assert any(
        item.code == ExtractionUncertaintyCode.LOW_CONFIDENCE
        for item in result.uncertainties
    )


def test_empty_audio_transcript_does_not_create_observations(db, storage):
    task_id = uuid4()
    evidence = make_evidence(storage, task_id, EvidenceType.AUDIO)

    transcription = AudioTranscriptionResult(
        source_evidence_id=evidence.id,
        transcript="",
        uncertainties=[
            ExtractionUncertainty(
                code=ExtractionUncertaintyCode.TRANSCRIPTION_UNAVAILABLE,
                message="No usable transcript.",
                source_evidence_ids=[evidence.id],
            )
        ],
    )

    extractor = MockAudioObservationExtractor([])

    configure_query(db, [evidence])

    service = make_service(
        db,
        storage,
        audio_transcriber=MockAudioTranscriptionProvider(transcription),
        audio_extractor=extractor,
    )

    result = service.extract(
        ExtractionRequest(
            task_id=task_id,
            evidence_ids=[evidence.id],
        )
    )

    assert result.proposed_observations == []
    assert result.uncertainties
    assert extractor.call_count == 1


def test_missing_evidence_record_is_rejected(db, storage):
    configure_query(db, [])

    service = make_service(db, storage)

    with pytest.raises(ExtractionEvidenceNotFoundError):
        service.extract(
            ExtractionRequest(
                task_id=uuid4(),
                evidence_ids=[uuid4()],
            )
        )
