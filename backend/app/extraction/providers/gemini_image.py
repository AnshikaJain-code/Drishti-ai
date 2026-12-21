
import json
import logging
import re
from typing import BinaryIO
from uuid import UUID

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
_MAX_PROVIDER_ERROR_MESSAGE_LENGTH = 500
_SENSITIVE_ASSIGNMENT_PATTERN = re.compile(
    r"""(?ix)
    (?P<prefix>["']?(?:x-goog-api-key|google[-_ ]?api[-_ ]?key|api[-_ ]?key|
    authorization|access[-_ ]?token|key)["']?\s*[:=]\s*)
    (?:bearer\s+)?(?:"[^"]*"|'[^']*'|[^\s,;}\]]+)
    """
)
_BEARER_TOKEN_PATTERN = re.compile(
    r"(?i)\bbearer\s+[^\s,;}\]]+"
)
_GOOGLE_API_KEY_PATTERN = re.compile(
    r"\bAIza[0-9A-Za-z_-]{20,}\b"
)


def _safe_provider_error_message(message: object) -> str:
    if not isinstance(message, str):
        return "No provider error message was provided."

    safe_message = _SENSITIVE_ASSIGNMENT_PATTERN.sub(
        r"\g<prefix>[REDACTED]",
        message,
    )
    safe_message = _BEARER_TOKEN_PATTERN.sub(
        "Bearer [REDACTED]",
        safe_message,
    )
    safe_message = _GOOGLE_API_KEY_PATTERN.sub("[REDACTED]", safe_message)
    safe_message = re.sub(r"[\r\n\t]+", " ", safe_message).strip()

    if len(safe_message) > _MAX_PROVIDER_ERROR_MESSAGE_LENGTH:
        return safe_message[: _MAX_PROVIDER_ERROR_MESSAGE_LENGTH - 3] + "..."
    return safe_message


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
- Coordinates must be normalized between 0 and 1.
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
                api_key=settings.gemini_api_key.get_secret_value()
            )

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
        except errors.APIError as exc:
            status_code = getattr(exc, "code", None)
            if isinstance(status_code, bool) or not isinstance(status_code, int):
                status_code = None
            logger.warning(
                "Gemini image extraction API request failed "
                "(exception_type=%s, status_code=%s, message=%s)",
                type(exc).__name__,
                status_code,
                _safe_provider_error_message(exc.message),
            )
            return self._unavailable(
                source_evidence_id,
                ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE,
                "Gemini image extraction service is unavailable.",
            )

        response_text = response.text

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

            except (KeyError, TypeError, ValueError, ValidationError):
                uncertainties.append(
                    ExtractionUncertainty(
                        code=ExtractionUncertaintyCode.IMAGE_AMBIGUOUS,
                        message=(
                            f"Gemini observation {index} was rejected because "
                            "its structure or image provenance was invalid."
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
