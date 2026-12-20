
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from groq import APIConnectionError

from app.extraction.providers.groq_audio import (
    GroqAudioTranscriptionProvider,
)
from app.extraction.schemas import ExtractionUncertaintyCode


@pytest.fixture
def evidence_id():
    return uuid4()


@pytest.fixture
def fake_client():
    client = MagicMock()
    return client


def test_transcribes_audio_with_timestamped_segments(
    evidence_id, fake_client
):
    fake_client.audio.transcriptions.with_raw_response.create.return_value.json.return_value = {
        "text": "Worker checked the equipment.",
        "segments": [
            {
                "start": 0.0,
                "end": 2.5,
                "text": "Worker checked the equipment.",
            }
        ],
    }

    provider = GroqAudioTranscriptionProvider(client=fake_client)
    source = BytesIO(b"fake audio")

    result = provider.transcribe(
        source,
        source_evidence_id=evidence_id,
        mime_type="audio/wav",
    )

    assert result.source_evidence_id == evidence_id
    assert result.transcript == "Worker checked the equipment."
    assert len(result.segments) == 1
    assert result.segments[0].start_seconds == 0.0
    assert result.segments[0].end_seconds == 2.5
    assert source.tell() == 0

    call_kwargs = (
        fake_client.audio.transcriptions.with_raw_response.create.call_args.kwargs
    )
    assert call_kwargs["response_format"] == "verbose_json"
    assert call_kwargs["timestamp_granularities"] == ["segment"]


def test_returns_uncertainty_when_credentials_are_missing(
    evidence_id, monkeypatch
):
    from app.extraction.providers import groq_audio

    monkeypatch.setattr(groq_audio.settings, "groq_api_key", None)

    provider = GroqAudioTranscriptionProvider()
    result = provider.transcribe(
        BytesIO(b"fake audio"),
        source_evidence_id=evidence_id,
        mime_type="audio/wav",
    )

    assert result.transcript == ""
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE
    )


def test_rejects_unsupported_mime_type(evidence_id, fake_client):
    provider = GroqAudioTranscriptionProvider(client=fake_client)

    result = provider.transcribe(
        BytesIO(b"fake audio"),
        source_evidence_id=evidence_id,
        mime_type="application/pdf",
    )

    assert result.transcript == ""
    fake_client.audio.transcriptions.with_raw_response.create.assert_not_called()


def test_rejects_empty_audio(evidence_id, fake_client):
    provider = GroqAudioTranscriptionProvider(client=fake_client)

    result = provider.transcribe(
        BytesIO(b""),
        source_evidence_id=evidence_id,
        mime_type="audio/wav",
    )

    assert result.transcript == ""
    fake_client.audio.transcriptions.with_raw_response.create.assert_not_called()


def test_handles_provider_connection_failure(evidence_id, fake_client):
    fake_client.audio.transcriptions.with_raw_response.create.side_effect = (
        APIConnectionError(request=MagicMock())
    )

    provider = GroqAudioTranscriptionProvider(client=fake_client)

    result = provider.transcribe(
        BytesIO(b"fake audio"),
        source_evidence_id=evidence_id,
        mime_type="audio/wav",
    )

    assert result.transcript == ""
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE
    )


def test_rejects_invalid_timestamp_segments(evidence_id, fake_client):
    fake_client.audio.transcriptions.with_raw_response.create.return_value.json.return_value = {
        "text": "Invalid timing",
        "segments": [
            {
                "start": 3.0,
                "end": 1.0,
                "text": "Invalid timing",
            }
        ],
    }

    provider = GroqAudioTranscriptionProvider(client=fake_client)

    result = provider.transcribe(
        BytesIO(b"fake audio"),
        source_evidence_id=evidence_id,
        mime_type="audio/wav",
    )

    assert result.transcript == ""
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE
    )
