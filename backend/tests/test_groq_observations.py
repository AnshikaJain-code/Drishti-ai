
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from groq import APIConnectionError

from app.extraction.providers.groq_observations import (
    GroqAudioObservationExtractor,
)
from app.extraction.schemas import (
    AudioTranscriptionResult,
    AudioTranscriptionSegment,
    ExtractionUncertaintyCode,
)


@pytest.fixture
def evidence_id():
    return uuid4()


@pytest.fixture
def transcription(evidence_id):
    return AudioTranscriptionResult(
        source_evidence_id=evidence_id,
        transcript="Worker checked the equipment.",
        segments=[
            AudioTranscriptionSegment(
                start_seconds=0.0,
                end_seconds=2.5,
                text="Worker checked the equipment.",
            )
        ],
    )


@pytest.fixture
def fake_client():
    return MagicMock()


def configure_response(fake_client, payload):
    fake_client.chat.completions.create.return_value.choices = [
        MagicMock(
            message=MagicMock(content=payload)
        )
    ]


def test_extracts_observations_with_verified_timestamp_provenance(
    evidence_id, transcription, fake_client
):
    configure_response(
        fake_client,
        """
        {
            "observations": [
                {
                    "observation_type": "equipment_check",
                    "extracted_value": "Equipment checked",
                    "confidence": 0.95,
                    "segment_indices": [0],
                    "supporting_excerpt": "Worker checked the equipment.",
                    "explanation": "The worker explicitly stated the check.",
                    "uncertainty_notes": []
                }
            ]
        }
        """,
    )

    provider = GroqAudioObservationExtractor(client=fake_client)

    result = provider.extract_observations(
        transcription,
        source_evidence_id=evidence_id,
    )

    assert result.source_evidence_id == evidence_id
    assert len(result.observations) == 1

    proposal = result.observations[0]

    assert proposal.observation_type == "equipment_check"
    assert proposal.extracted_value == "Equipment checked"
    assert proposal.review_status == "proposed"

    reference = proposal.source_references[0]

    assert reference.evidence_id == evidence_id
    assert reference.audio_start_seconds == 0.0
    assert reference.audio_end_seconds == 2.5
    assert reference.supporting_excerpt == (
        "Worker checked the equipment."
    )

    kwargs = fake_client.chat.completions.create.call_args.kwargs

    assert kwargs["temperature"] == 0.0
    assert kwargs["response_format"] == {"type": "json_object"}


def test_returns_uncertainty_when_credentials_are_missing(
    evidence_id, transcription, monkeypatch
):
    from app.extraction.providers import groq_observations

    monkeypatch.setattr(
        groq_observations.settings,
        "groq_api_key",
        None,
    )

    provider = GroqAudioObservationExtractor()

    result = provider.extract_observations(
        transcription,
        source_evidence_id=evidence_id,
    )

    assert result.observations == []
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE
    )


def test_skips_llm_when_transcript_is_empty(evidence_id, fake_client):
    empty_transcription = AudioTranscriptionResult(
        source_evidence_id=evidence_id,
        transcript="",
    )

    provider = GroqAudioObservationExtractor(client=fake_client)

    result = provider.extract_observations(
        empty_transcription,
        source_evidence_id=evidence_id,
    )

    assert result.observations == []
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.TRANSCRIPTION_UNAVAILABLE
    )

    fake_client.chat.completions.create.assert_not_called()


def test_rejects_mismatched_evidence_id(transcription, fake_client):
    provider = GroqAudioObservationExtractor(client=fake_client)

    with pytest.raises(ValueError):
        provider.extract_observations(
            transcription,
            source_evidence_id=uuid4(),
        )

    fake_client.chat.completions.create.assert_not_called()


def test_rejects_invalid_segment_indices(
    evidence_id, transcription, fake_client
):
    configure_response(
        fake_client,
        """
        {
            "observations": [
                {
                    "observation_type": "equipment_check",
                    "extracted_value": "Checked",
                    "confidence": 0.9,
                    "segment_indices": [99],
                    "explanation": "Invalid source",
                    "uncertainty_notes": []
                }
            ]
        }
        """,
    )

    provider = GroqAudioObservationExtractor(client=fake_client)

    result = provider.extract_observations(
        transcription,
        source_evidence_id=evidence_id,
    )

    assert result.observations == []
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.AUDIO_UNCLEAR
    )


def test_handles_invalid_json_response(
    evidence_id, transcription, fake_client
):
    configure_response(fake_client, "not valid json")

    provider = GroqAudioObservationExtractor(client=fake_client)

    result = provider.extract_observations(
        transcription,
        source_evidence_id=evidence_id,
    )

    assert result.observations == []
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE
    )


def test_handles_provider_connection_failure(
    evidence_id, transcription, fake_client
):
    fake_client.chat.completions.create.side_effect = (
        APIConnectionError(request=MagicMock())
    )

    provider = GroqAudioObservationExtractor(client=fake_client)

    result = provider.extract_observations(
        transcription,
        source_evidence_id=evidence_id,
    )

    assert result.observations == []
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE
    )
