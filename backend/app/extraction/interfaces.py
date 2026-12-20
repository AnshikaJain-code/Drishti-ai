from typing import BinaryIO, Protocol
from uuid import UUID

from app.extraction.schemas import (
    AudioObservationResult,
    AudioTranscriptionResult,
    VisualExtractionResult,
)


class AudioTranscriptionProvider(Protocol):
    def transcribe(
        self,
        source: BinaryIO,
        *,
        source_evidence_id: UUID,
        mime_type: str,
    ) -> AudioTranscriptionResult: ...


class AudioObservationExtractor(Protocol):
    def extract_observations(
        self,
        transcription: AudioTranscriptionResult,
        *,
        source_evidence_id: UUID,
    ) -> AudioObservationResult: ...


class ImageObservationProvider(Protocol):
    def extract_observations(
        self,
        source: BinaryIO,
        *,
        source_evidence_id: UUID,
        mime_type: str,
    ) -> VisualExtractionResult: ...
