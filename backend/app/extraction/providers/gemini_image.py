
import json
import logging
import math
import random
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import BinaryIO
from uuid import UUID

import httpx
from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from app.core.config import settings
from app.extraction.schemas import (
    ExtractionModality,
    ExtractionUncertainty,
    ExtractionUncertaintyCode,
    ImageRegion,
    ObservationProposal,
    SourceReference,
    VisualExtractionResult,
)

logger = logging.getLogger(__name__)
_MAX_ATTEMPTS = 3
_RETRYABLE_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
_BASE_RETRY_DELAY_SECONDS = 0.5
_MAX_RETRY_DELAY_SECONDS = 8.0
_MAX_RETRY_AFTER_SECONDS = 30.0


def _retry_after_seconds(value: str | None) -> float | None:
    if not value:
        return None

    try:
        delay = float(value)
    except ValueError:
        try:
            retry_at = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return None
        if retry_at.tzinfo is None:
            retry_at = retry_at.replace(tzinfo=timezone.utc)
        delay = (retry_at - datetime.now(timezone.utc)).total_seconds()

    if not math.isfinite(delay):
        return None
    return max(delay, 0.0)


def _retry_delay_seconds(
    failed_attempt: int,
    retry_after: str | None,
) -> float | None:
    backoff_ceiling = min(
        _BASE_RETRY_DELAY_SECONDS * (2 ** (failed_attempt - 1)),
        _MAX_RETRY_DELAY_SECONDS,
    )
    jittered_backoff = random.uniform(0.0, backoff_ceiling)
    server_delay = _retry_after_seconds(retry_after)
    if server_delay is not None:
        if server_delay > _MAX_RETRY_AFTER_SECONDS:
            return None
        return max(jittered_backoff, server_delay)
    return jittered_backoff


def _validation_rejection_reason(error: Exception) -> str:
    if isinstance(error, KeyError):
        return f"required field {error.args[0]!r} is missing."

    if isinstance(error, ValidationError):
        details = error.errors(include_input=False)
        if details:
            first_error = details[0]
            location_parts = first_error.get("loc", ())
            location = ".".join(
                str(part) for part in location_parts
            ) or "observation"
            if (
                len(location_parts) == 1
                and location_parts[0] in {"x", "y"}
                and first_error["type"] in {
                    "greater_than_equal",
                    "less_than_equal",
                }
            ):
                return (
                    f"image_region.{location_parts[0]} must be a normalized "
                    "coordinate from 0 to 1; pixel and percentage units "
                    "are not inferred."
                )
            if (
                len(location_parts) == 1
                and location_parts[0] in {"width", "height"}
            ):
                return (
                    f"image_region.{location_parts[0]} must be a positive "
                    "normalized extent no greater than 1; pixel and "
                    "percentage units are not inferred."
                )
            message = first_error.get("msg", "failed validation")
            return (
                f"field {location!r} failed validation: {message}"
            )

    if isinstance(error, ValueError) and str(error):
        return str(error)

    return "a required field has an invalid type."


def _failure_category(status_code: int | None) -> str:
    if status_code == 429:
        return "rate_limited"
    if status_code in _RETRYABLE_STATUS_CODES:
        return "server_error"
    if status_code in {401, 403}:
        return "authentication_error"
    if status_code is not None and 400 <= status_code < 500:
        return "client_error"
    return "api_error"


class GeminiImageObservationProvider:
    """Extract proposed, image-grounded observations using Gemini."""

    _SUPPORTED_MIME_TYPES = {
        "image/jpeg",
        "image/png",
        "image/webp",
        "image/heic",
        "image/heif",
    }

    _PROMPT = """
Analyze the supplied image and extract only directly visible observations.

Return a JSON object with this exact structure:
{
  "observations": [
    {
      "observation_type": "short descriptive category",
      "extracted_value": "observed value or a JSON object",
      "confidence": 0.0,
      "image_region": {
        "x": 0.0,
        "y": 0.0,
        "width": 0.5,
        "height": 0.5
      },
      "explanation": "brief visual explanation",
      "uncertainty_notes": []
    }
  ]
}

Rules:
- x, y, width, and height must be normalized fractions between 0 and 1.
- Do not return pixel or percentage coordinates.
- Do not estimate an image region if normalized coordinates are uncertain.
- Origin (0, 0) is the top-left corner.
- Every image region must fit completely inside the image.
- Only report observations supported by visible pixels.
- Do not infer hidden conditions, causes, identity, or intent.
- Do not invent measurements or exact values that are not visible.
- Use lower confidence when visibility is limited.
- If nothing reliable can be observed, return an empty observations list.
- Do not include Markdown fences or additional text.
"""

    def __init__(
        self,
        client: genai.Client | None = None,
        model: str | None = None,
    ) -> None:
        self._client = client
        self._model = model or settings.gemini_vision_model

    def extract_observations(
        self,
        source: BinaryIO,
        *,
        source_evidence_id: UUID,
        mime_type: str,
    ) -> VisualExtractionResult:
        if mime_type.lower() not in self._SUPPORTED_MIME_TYPES:
            return self._unavailable(
                source_evidence_id,
                ExtractionUncertaintyCode.IMAGE_AMBIGUOUS,
                f"Unsupported image MIME type: {mime_type}.",
            )

        try:
            original_position = source.tell()
        except (AttributeError, OSError):
            original_position = None

        try:
            image_bytes = source.read()
        finally:
            if original_position is not None:
                try:
                    source.seek(original_position)
                except (AttributeError, OSError):
                    pass

        if not isinstance(image_bytes, bytes) or not image_bytes:
            return self._unavailable(
                source_evidence_id,
                ExtractionUncertaintyCode.IMAGE_AMBIGUOUS,
                "The image source is empty or unreadable.",
            )

        if self._client is None:
            if settings.gemini_api_key is None:
                return self._unavailable(
                    source_evidence_id,
                    ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE,
                    "Gemini API credentials are not configured.",
                )

            self._client = genai.Client(
                api_key=settings.gemini_api_key.get_secret_value(),
                http_options=types.HttpOptions(
                    retry_options=types.HttpRetryOptions(attempts=1)
                ),
            )

        response = None
        for attempt in range(1, _MAX_ATTEMPTS + 1):
            try:
                response = self._client.models.generate_content(
                    model=self._model,
                    contents=[
                        self._PROMPT,
                        types.Part.from_bytes(
                            data=image_bytes,
                            mime_type=mime_type.lower(),
                        ),
                    ],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.0,
                    ),
                )
                break
            except errors.APIError as exc:
                status_code = exc.code
                category = _failure_category(status_code)
                retryable = status_code in _RETRYABLE_STATUS_CODES
                response_headers = getattr(
                    getattr(exc, "response", None),
                    "headers",
                    None,
                )
                retry_after = (
                    response_headers.get("Retry-After")
                    if response_headers is not None
                    else None
                )
                retry_delay = (
                    _retry_delay_seconds(attempt, retry_after)
                    if retryable and attempt < _MAX_ATTEMPTS
                    else None
                )
                should_retry = retry_delay is not None
                logger.warning(
                    "Gemini image extraction request failed "
                    "(attempt=%s/%s, status_code=%s, "
                    "failure_category=%s, retrying=%s)",
                    attempt,
                    _MAX_ATTEMPTS,
                    status_code,
                    category,
                    should_retry,
                )
                if retry_delay is not None:
                    time.sleep(retry_delay)
                    continue
                return self._unavailable(
                    source_evidence_id,
                    ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE,
                    self._api_failure_message(
                        status_code,
                        retryable,
                        attempts=attempt,
                        retry_deferred=(
                            retryable
                            and attempt < _MAX_ATTEMPTS
                            and retry_delay is None
                        ),
                    ),
                )
            except httpx.TransportError as exc:
                category = (
                    "timeout"
                    if isinstance(exc, httpx.TimeoutException)
                    else "network_error"
                )
                should_retry = attempt < _MAX_ATTEMPTS
                logger.warning(
                    "Gemini image extraction request failed "
                    "(attempt=%s/%s, status_code=None, "
                    "failure_category=%s, retrying=%s)",
                    attempt,
                    _MAX_ATTEMPTS,
                    category,
                    should_retry,
                )
                if should_retry:
                    time.sleep(_retry_delay_seconds(attempt, None))
                    continue
                return self._unavailable(
                    source_evidence_id,
                    ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE,
                    "Gemini image extraction service remained unreachable "
                    f"after {_MAX_ATTEMPTS} attempts.",
                )

        response_text = getattr(response, "text", None)

        if not isinstance(response_text, str) or not response_text.strip():
            return self._unavailable(
                source_evidence_id,
                ExtractionUncertaintyCode.IMAGE_AMBIGUOUS,
                "Gemini returned an empty image extraction response.",
            )

        try:
            payload = json.loads(response_text)
        except (json.JSONDecodeError, TypeError):
            return self._unavailable(
                source_evidence_id,
                ExtractionUncertaintyCode.IMAGE_AMBIGUOUS,
                "Gemini returned malformed JSON.",
            )

        if not isinstance(payload, dict):
            return self._unavailable(
                source_evidence_id,
                ExtractionUncertaintyCode.IMAGE_AMBIGUOUS,
                "Gemini returned an invalid response structure.",
            )

        raw_observations = payload.get("observations")

        if not isinstance(raw_observations, list):
            return self._unavailable(
                source_evidence_id,
                ExtractionUncertaintyCode.IMAGE_AMBIGUOUS,
                "Gemini response did not contain an observations list.",
            )

        observations = []
        uncertainties = []

        for index, item in enumerate(raw_observations):
            try:
                if not isinstance(item, dict):
                    raise ValueError("Observation must be a JSON object.")

                region_data = item.get("image_region")
                if not isinstance(region_data, dict):
                    raise ValueError("Image region is missing.")

                region = ImageRegion.model_validate(region_data)

                proposal = ObservationProposal(
                    observation_type=item["observation_type"],
                    extracted_value=item["extracted_value"],
                    confidence=item.get("confidence"),
                    source_references=[
                        SourceReference(
                            evidence_id=source_evidence_id,
                            modality=ExtractionModality.IMAGE,
                            image_region=region,
                        )
                    ],
                    explanation=item.get("explanation"),
                    uncertainty_notes=item.get("uncertainty_notes", []),
                    review_status="proposed",
                )

                observations.append(proposal)

            except (KeyError, TypeError, ValueError, ValidationError) as exc:
                uncertainties.append(
                    ExtractionUncertainty(
                        code=ExtractionUncertaintyCode.IMAGE_AMBIGUOUS,
                        message=(
                            f"Gemini observation {index} was rejected: "
                            f"{_validation_rejection_reason(exc)}"
                        ),
                        source_evidence_ids=[source_evidence_id],
                    )
                )

        return VisualExtractionResult(
            source_evidence_id=source_evidence_id,
            observations=observations,
            uncertainties=uncertainties,
        )

    @staticmethod
    def _api_failure_message(
        status_code: int | None,
        retryable: bool,
        *,
        attempts: int,
        retry_deferred: bool,
    ) -> str:
        if retry_deferred:
            return (
                "Gemini requested a longer retry delay than this extraction "
                "allows; no additional attempt was made."
            )
        if retryable:
            return (
                "Gemini image extraction service is temporarily unavailable "
                f"after {attempts} attempts."
            )
        if status_code in {401, 403}:
            return (
                "Gemini authentication failed; check the configured "
                "provider credentials."
            )
        if status_code is not None and 400 <= status_code < 500:
            return (
                "Gemini rejected the image extraction request "
                f"(HTTP {status_code})."
            )
        return "Gemini image extraction request failed."

    @staticmethod
    def _unavailable(
        source_evidence_id: UUID,
        code: ExtractionUncertaintyCode,
        message: str,
    ) -> VisualExtractionResult:
        return VisualExtractionResult(
            source_evidence_id=source_evidence_id,
            uncertainties=[
                ExtractionUncertainty(
                    code=code,
                    message=message,
                    source_evidence_ids=[source_evidence_id],
                )
            ],
        )
