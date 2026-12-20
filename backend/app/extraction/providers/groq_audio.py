
from typing import BinaryIO
from uuid import UUID

from groq import APIConnectionError, APIStatusError, APITimeoutError, Groq

from app.core.config import settings
from app.extraction.schemas import (
    AudioTranscriptionResult,
    AudioTranscriptionSegment,
    ExtractionUncertainty,
    ExtractionUncertaintyCode,
)


class GroqAudioTranscriptionProvider:
    """Transcribe audio using Groq Whisper with timestamped segments."""

    _MIME_EXTENSIONS = {
        "audio/flac": "flac",
        "audio/mpeg": "mp3",
        "audio/mp4": "m4a",
        "audio/mp4a-latm": "m4a",
        "audio/ogg": "ogg",
        "audio/wav": "wav",
        "audio/x-wav": "wav",
        "audio/webm": "webm",
        "video/mp4": "mp4",
    }

    def __init__(
        self,
        client: Groq | None = None,
        model: str | None = None,
    ) -> None:
        self._client = client
        self._model = model or settings.groq_transcription_model

    def transcribe(
        self,
        source: BinaryIO,
        *,
        source_evidence_id: UUID,
        mime_type: str,
    ) -> AudioTranscriptionResult:
        if self._client is None:
            if settings.groq_api_key is None:
                return self._unavailable(
                    source_evidence_id,
                    "Groq API credentials are not configured.",
                )

            self._client = Groq(
                api_key=settings.groq_api_key.get_secret_value()
            )

        extension = self._MIME_EXTENSIONS.get(mime_type.lower())
        if extension is None:
            return self._unavailable(
                source_evidence_id,
                f"Unsupported audio MIME type: {mime_type}.",
            )

        try:
            original_position = source.tell()
        except (AttributeError, OSError):
            original_position = None

        try:
            audio_bytes = source.read()
        finally:
            if original_position is not None:
                try:
                    source.seek(original_position)
                except (AttributeError, OSError):
                    pass

        if not isinstance(audio_bytes, bytes) or not audio_bytes:
            return self._unavailable(
                source_evidence_id,
                "The audio source is empty or unreadable.",
            )

        try:
            raw_response = (
                self._client.audio.transcriptions
                .with_raw_response.create(
                    file=(f"evidence.{extension}", audio_bytes, mime_type),
                    model=self._model,
                    response_format="verbose_json",
                    timestamp_granularities=["segment"],
                    temperature=0.0,
                )
            )
            payload = raw_response.json()

        except (APIConnectionError, APITimeoutError):
            return self._unavailable(
                source_evidence_id,
                "Groq transcription service is temporarily unreachable.",
            )
        except APIStatusError:
            return self._unavailable(
                source_evidence_id,
                "Groq rejected the transcription request.",
            )
        except (ValueError, TypeError):
            return self._unavailable(
                source_evidence_id,
                "Groq returned an invalid transcription response.",
            )

        if not isinstance(payload, dict):
            return self._unavailable(
                source_evidence_id,
                "Groq returned an invalid transcription response.",
            )

        transcript = (payload.get("text") or "").strip()

        segments = []
        for segment in payload.get("segments") or []:
            if not isinstance(segment, dict):
                continue

            segment_text = (segment.get("text") or "").strip()
            if not segment_text:
                continue

            try:
                segments.append(
                    AudioTranscriptionSegment(
                        start_seconds=segment["start"],
                        end_seconds=segment["end"],
                        text=segment_text,
                    )
                )
            except (KeyError, TypeError, ValueError):
                return self._unavailable(
                    source_evidence_id,
                    "Groq returned invalid timestamp segments.",
                )

        uncertainties = []
        if not transcript:
            uncertainties.append(
                ExtractionUncertainty(
                    code=ExtractionUncertaintyCode.TRANSCRIPTION_UNAVAILABLE,
                    message="The provider returned an empty transcript.",
                    source_evidence_ids=[source_evidence_id],
                )
            )

        return AudioTranscriptionResult(
            source_evidence_id=source_evidence_id,
            transcript=transcript,
            segments=segments,
            uncertainties=uncertainties,
        )

    @staticmethod
    def _unavailable(
        source_evidence_id: UUID,
        message: str,
    ) -> AudioTranscriptionResult:
        return AudioTranscriptionResult(
            source_evidence_id=source_evidence_id,
            transcript="",
            uncertainties=[
                ExtractionUncertainty(
                    code=ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE,
                    message=message,
                    source_evidence_ids=[source_evidence_id],
                )
            ],
        )
