import logging
from io import BytesIO
from unittest.mock import MagicMock
from uuid import uuid4

import pytest

from app.extraction.providers.gemini_image import (
    GeminiImageObservationProvider,
)
from app.extraction.schemas import ExtractionUncertaintyCode


@pytest.fixture
def evidence_id():
    return uuid4()


@pytest.fixture
def fake_client():
    return MagicMock()


def valid_response():
    return {
        "observations": [
            {
                "observation_type": "visible_object",
                "extracted_value": "A safety helmet",
                "confidence": 0.95,
                "image_region": {
                    "x": 0.1,
                    "y": 0.2,
                    "width": 0.4,
                    "height": 0.5,
                },
                "explanation": "A helmet is visibly present.",
                "uncertainty_notes": [],
            }
        ]
    }


def configure_response(fake_client, payload):
    response = MagicMock()
    response.text = payload
    fake_client.models.generate_content.return_value = response


def test_extracts_image_observations_with_provenance(
    evidence_id, fake_client
):
    import json

    configure_response(fake_client, json.dumps(valid_response()))

    provider = GeminiImageObservationProvider(client=fake_client)
    source = BytesIO(b"fake image bytes")

    result = provider.extract_observations(
        source,
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert result.source_evidence_id == evidence_id
    assert len(result.observations) == 1

    observation = result.observations[0]
    assert observation.observation_type == "visible_object"
    assert observation.extracted_value == "A safety helmet"
    assert observation.review_status == "proposed"

    reference = observation.source_references[0]
    assert reference.evidence_id == evidence_id
    assert reference.image_region.x == 0.1
    assert reference.image_region.width == 0.4

    assert source.tell() == 0


def test_returns_uncertainty_when_credentials_are_missing(
    evidence_id, monkeypatch
):
    from app.extraction.providers import gemini_image

    monkeypatch.setattr(gemini_image.settings, "gemini_api_key", None)

    provider = GeminiImageObservationProvider()
    result = provider.extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert result.observations == []
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE
    )


def test_rejects_unsupported_mime_type(evidence_id, fake_client):
    provider = GeminiImageObservationProvider(client=fake_client)

    result = provider.extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="application/pdf",
    )

    assert result.observations == []
    fake_client.models.generate_content.assert_not_called()


def test_rejects_empty_image(evidence_id, fake_client):
    provider = GeminiImageObservationProvider(client=fake_client)

    result = provider.extract_observations(
        BytesIO(b""),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert result.observations == []
    fake_client.models.generate_content.assert_not_called()


def test_handles_malformed_json(evidence_id, fake_client):
    configure_response(fake_client, "not valid json")

    provider = GeminiImageObservationProvider(client=fake_client)

    result = provider.extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert result.observations == []
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.IMAGE_AMBIGUOUS
    )


def test_rejects_invalid_image_region(evidence_id, fake_client):
    payload = valid_response()
    payload["observations"][0]["image_region"] = {
        "x": 0.9,
        "y": 0.2,
        "width": 0.5,
        "height": 0.5,
    }

    import json

    configure_response(fake_client, json.dumps(payload))

    provider = GeminiImageObservationProvider(client=fake_client)

    result = provider.extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert result.observations == []
    assert len(result.uncertainties) == 1
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.IMAGE_AMBIGUOUS
    )


def test_handles_provider_api_failure_logs_safely_and_preserves_uncertainty(
    evidence_id,
    fake_client,
    caplog: pytest.LogCaptureFixture,
):
    from google.genai import errors

    api_key = f"AIza{'A' * 35}"
    bearer_token = "test-bearer-secret"
    message = (
        f"api_key={api_key}; Authorization: Bearer {bearer_token}; "
        + ("provider detail " * 50)
    )
    fake_client.models.generate_content.side_effect = errors.APIError(
        code=503,
        response_json={
            "error": {"message": message},
            "image_bytes": "image-content-must-not-be-logged",
        },
    )

    provider = GeminiImageObservationProvider(client=fake_client)

    with caplog.at_level(
        logging.WARNING,
        logger="app.extraction.providers.gemini_image",
    ):
        result = provider.extract_observations(
            BytesIO(b"fake image"),
            source_evidence_id=evidence_id,
            mime_type="image/jpeg",
        )

    assert result.observations == []
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE
    )
    assert result.uncertainties[0].message == (
        "Gemini image extraction service is unavailable."
    )
    assert "exception_type=APIError" in caplog.text
    assert "status_code=503" in caplog.text
    assert "[REDACTED]" in caplog.text
    assert api_key not in caplog.text
    assert bearer_token not in caplog.text
    assert "image-content-must-not-be-logged" not in caplog.text
    record = caplog.records[-1]
    logged_message = record.getMessage().split("message=", maxsplit=1)[1][:-1]
    assert len(logged_message) <= 500