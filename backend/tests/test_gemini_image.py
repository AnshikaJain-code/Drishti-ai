import copy
import json
import logging
from io import BytesIO
from unittest.mock import MagicMock
from uuid import uuid4

import httpx
import pytest
from google.genai import errors
from pydantic import SecretStr

from app.extraction.providers.gemini_image import (
    GeminiImageObservationProvider,
)
from app.extraction.schemas import ExtractionUncertaintyCode, ImageRegion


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
    assert "normalized image region must fit within image bounds" in (
        result.uncertainties[0].message
    )


def test_accepts_full_image_normalized_boundary_region(
    evidence_id, fake_client
):
    payload = valid_response()
    payload["observations"][0]["image_region"] = {
        "x": 0.0,
        "y": 0.0,
        "width": 1.0,
        "height": 1.0,
    }
    configure_response(fake_client, json.dumps(payload))

    result = GeminiImageObservationProvider(client=fake_client).extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert len(result.observations) == 1
    assert result.uncertainties == []
    assert result.observations[0].source_references[0].image_region == (
        ImageRegion(x=0.0, y=0.0, width=1.0, height=1.0)
    )


def test_reports_actionable_uncertainty_for_out_of_range_y(
    evidence_id, fake_client
):
    payload = valid_response()
    payload["observations"][0]["image_region"] = {
        "x": 0.1,
        "y": 1.2,
        "width": 0.2,
        "height": 0.2,
    }
    configure_response(fake_client, json.dumps(payload))

    result = GeminiImageObservationProvider(client=fake_client).extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert result.observations == []
    assert "image_region.y must be a normalized coordinate from 0 to 1" in (
        result.uncertainties[0].message
    )
    assert "pixel and percentage units are not inferred" in (
        result.uncertainties[0].message
    )


@pytest.mark.parametrize(
    "region",
    [
        {"x": 200, "y": 100, "width": 50, "height": 40},
        {"x": 80, "y": 20, "width": 10, "height": 5},
    ],
)
def test_rejects_unlabelled_non_normalized_coordinates_without_conversion(
    evidence_id, fake_client, region
):
    payload = valid_response()
    payload["observations"][0]["image_region"] = region
    configure_response(fake_client, json.dumps(payload))

    result = GeminiImageObservationProvider(client=fake_client).extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert result.observations == []
    assert len(result.uncertainties) == 1
    assert "normalized coordinate from 0 to 1" in (
        result.uncertainties[0].message
    )
    assert "pixel and percentage units are not inferred" in (
        result.uncertainties[0].message
    )


def test_valid_image_observations_do_not_emit_ambiguity(
    evidence_id, fake_client
):
    payload = valid_response()
    second_observation = copy.deepcopy(payload["observations"][0])
    second_observation["observation_type"] = "another_visible_object"
    payload["observations"].append(second_observation)
    configure_response(fake_client, json.dumps(payload))

    result = GeminiImageObservationProvider(client=fake_client).extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert len(result.observations) == 2
    assert result.uncertainties == []


def test_rejects_invalid_observation_without_discarding_valid_one(
    evidence_id, fake_client
):
    payload = valid_response()
    payload["observations"].append(
        {
            "observation_type": "incomplete_observation",
            "confidence": 0.7,
            "image_region": {
                "x": 0.1,
                "y": 0.1,
                "width": 0.2,
                "height": 0.2,
            },
        }
    )
    configure_response(fake_client, json.dumps(payload))

    result = GeminiImageObservationProvider(client=fake_client).extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert len(result.observations) == 1
    assert len(result.uncertainties) == 1
    assert "Gemini observation 1 was rejected" in result.uncertainties[0].message
    assert "required field 'extracted_value' is missing" in (
        result.uncertainties[0].message
    )


@pytest.mark.parametrize("status_code", [500, 502, 503, 504])
def test_retries_temporary_server_failure_then_succeeds(
    evidence_id, fake_client, monkeypatch, status_code
):
    from app.extraction.providers import gemini_image

    configure_response(fake_client, json.dumps(valid_response()))
    success_response = fake_client.models.generate_content.return_value
    fake_client.models.generate_content.side_effect = [
        errors.APIError(
            code=status_code,
            response_json={"error": {"message": "temporarily busy"}},
        ),
        success_response,
    ]
    sleep_calls = []
    monkeypatch.setattr(gemini_image.time, "sleep", sleep_calls.append)
    monkeypatch.setattr(gemini_image.random, "uniform", lambda *_: 0.25)

    result = GeminiImageObservationProvider(client=fake_client).extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert len(result.observations) == 1
    assert result.uncertainties == []
    assert fake_client.models.generate_content.call_count == 2
    assert sleep_calls == [0.25]


def test_retries_503_at_most_three_attempts(
    evidence_id, fake_client, monkeypatch
):
    from app.extraction.providers import gemini_image

    fake_client.models.generate_content.side_effect = errors.APIError(
        code=503,
        response_json={"error": {"message": "temporarily busy"}},
    )
    sleep_calls = []
    monkeypatch.setattr(gemini_image.time, "sleep", sleep_calls.append)
    monkeypatch.setattr(gemini_image.random, "uniform", lambda *_: 0.1)

    result = GeminiImageObservationProvider(client=fake_client).extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert result.observations == []
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE
    )
    assert "temporarily unavailable after 3 attempts" in (
        result.uncertainties[0].message
    )
    assert fake_client.models.generate_content.call_count == 3
    assert sleep_calls == [0.1, 0.1]


def test_honors_retry_after_for_rate_limit(
    evidence_id, fake_client, monkeypatch
):
    from app.extraction.providers import gemini_image

    configure_response(fake_client, json.dumps(valid_response()))
    success_response = fake_client.models.generate_content.return_value
    fake_client.models.generate_content.side_effect = [
        errors.APIError(
            code=429,
            response_json={"error": {"message": "rate limited"}},
            response=httpx.Response(429, headers={"Retry-After": "3"}),
        ),
        success_response,
    ]
    sleep_calls = []
    monkeypatch.setattr(gemini_image.time, "sleep", sleep_calls.append)
    monkeypatch.setattr(gemini_image.random, "uniform", lambda *_: 0.1)

    result = GeminiImageObservationProvider(client=fake_client).extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert len(result.observations) == 1
    assert result.uncertainties == []
    assert sleep_calls == [3.0]
    assert fake_client.models.generate_content.call_count == 2


def test_does_not_retry_before_long_retry_after(
    evidence_id, fake_client, monkeypatch
):
    from app.extraction.providers import gemini_image

    fake_client.models.generate_content.side_effect = errors.APIError(
        code=429,
        response_json={"error": {"message": "rate limited"}},
        response=httpx.Response(429, headers={"Retry-After": "31"}),
    )
    sleep_calls = []
    monkeypatch.setattr(gemini_image.time, "sleep", sleep_calls.append)
    monkeypatch.setattr(gemini_image.random, "uniform", lambda *_: 0.1)

    result = GeminiImageObservationProvider(client=fake_client).extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert result.observations == []
    assert "no additional attempt was made" in result.uncertainties[0].message
    assert fake_client.models.generate_content.call_count == 1
    assert sleep_calls == []


def test_retries_temporary_network_timeout(
    evidence_id, fake_client, monkeypatch
):
    from app.extraction.providers import gemini_image

    configure_response(fake_client, json.dumps(valid_response()))
    success_response = fake_client.models.generate_content.return_value
    fake_client.models.generate_content.side_effect = [
        httpx.TimeoutException("request timed out"),
        success_response,
    ]
    sleep_calls = []
    monkeypatch.setattr(gemini_image.time, "sleep", sleep_calls.append)
    monkeypatch.setattr(gemini_image.random, "uniform", lambda *_: 0.2)

    result = GeminiImageObservationProvider(client=fake_client).extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert len(result.observations) == 1
    assert result.uncertainties == []
    assert fake_client.models.generate_content.call_count == 2
    assert sleep_calls == [0.2]


def test_sdk_automatic_retries_are_disabled(
    evidence_id, fake_client, monkeypatch
):
    from app.extraction.providers import gemini_image

    configure_response(fake_client, json.dumps(valid_response()))
    client_factory = MagicMock(return_value=fake_client)
    monkeypatch.setattr(gemini_image.genai, "Client", client_factory)
    monkeypatch.setattr(
        gemini_image.settings,
        "gemini_api_key",
        SecretStr("fake-test-key"),
    )

    GeminiImageObservationProvider().extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    retry_options = client_factory.call_args.kwargs[
        "http_options"
    ].retry_options
    assert retry_options.attempts == 1


def test_does_not_retry_authentication_failure(
    evidence_id, fake_client, monkeypatch
):
    from app.extraction.providers import gemini_image

    fake_client.models.generate_content.side_effect = errors.APIError(
        code=401,
        response_json={"error": {"message": "invalid credentials"}},
    )
    sleep_calls = []
    monkeypatch.setattr(gemini_image.time, "sleep", sleep_calls.append)

    result = GeminiImageObservationProvider(client=fake_client).extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert result.observations == []
    assert "authentication failed" in result.uncertainties[0].message
    assert fake_client.models.generate_content.call_count == 1
    assert sleep_calls == []


@pytest.mark.parametrize("status_code", [400, 403])
def test_does_not_retry_permanent_client_failures(
    evidence_id, fake_client, monkeypatch, status_code
):
    from app.extraction.providers import gemini_image

    fake_client.models.generate_content.side_effect = errors.APIError(
        code=status_code,
        response_json={"error": {"message": "permanent client failure"}},
    )
    sleep_calls = []
    monkeypatch.setattr(gemini_image.time, "sleep", sleep_calls.append)

    result = GeminiImageObservationProvider(client=fake_client).extract_observations(
        BytesIO(b"fake image"),
        source_evidence_id=evidence_id,
        mime_type="image/jpeg",
    )

    assert result.observations == []
    assert result.uncertainties[0].code == (
        ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE
    )
    assert fake_client.models.generate_content.call_count == 1
    assert sleep_calls == []


def test_handles_provider_api_failure_logs_safely_and_preserves_uncertainty(
    evidence_id,
    fake_client,
    caplog: pytest.LogCaptureFixture,
):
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
        "Gemini image extraction service is temporarily unavailable "
        "after 3 attempts."
    )
    assert "attempt=3/3" in caplog.text
    assert "status_code=503" in caplog.text
    assert "failure_category=server_error" in caplog.text
    assert api_key not in caplog.text
    assert bearer_token not in caplog.text
    assert "image-content-must-not-be-logged" not in caplog.text
    assert fake_client.models.generate_content.call_count == 3