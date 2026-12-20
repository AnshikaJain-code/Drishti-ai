from typing import BinaryIO
from uuid import UUID

from app.extraction.schemas import (
    AudioObservationResult,
    AudioTranscriptionResult,
    ExtractionModality,
    ExtractionUncertainty,
    ExtractionUncertaintyCode,
    ObservationProposal,
    VisualExtractionResult,
)


def _copy_observations_with_provenance(
    observations: list[ObservationProposal],
    *,
    source_evidence_id: UUID,
    modality: ExtractionModality,
) -> list[ObservationProposal]:
    validated_observations: list[ObservationProposal] = []
    for observation in observations:
        validated = ObservationProposal.model_validate(observation.model_dump())
        for reference in validated.source_references:
            if reference.evidence_id != source_evidence_id:
                raise ValueError(
                    "Observation source evidence ID must match the requested source."
                )
            if reference.modality is not modality:
                raise ValueError(
                    f"Observation sources must use the {modality.value} modality."
                )
        validated_observations.append(validated)
    return validated_observations


class MockAudioTranscriptionProvider:
    def __init__(
        self,
        result: AudioTranscriptionResult | None = None,
    ) -> None:
        self.result = result
        self.call_count = 0
        self.last_source_evidence_id: UUID | None = None
        self.last_mime_type: str | None = None

    def transcribe(
        self,
        source: BinaryIO,
        *,
        source_evidence_id: UUID,
        mime_type: str,
    ) -> AudioTranscriptionResult:
        self.call_count += 1
        self.last_source_evidence_id = source_evidence_id
        self.last_mime_type = mime_type
        if self.result is None:
            return AudioTranscriptionResult(
                source_evidence_id=source_evidence_id,
                transcript="",
                uncertainties=[
                    ExtractionUncertainty(
                        code=ExtractionUncertaintyCode.TRANSCRIPTION_UNAVAILABLE,
                        message="No mock transcription was configured.",
                    )
                ],
            )

        result = AudioTranscriptionResult.model_validate(self.result.model_dump())
        if result.source_evidence_id != source_evidence_id:
            raise ValueError(
                "Transcription source evidence ID must match the requested source."
            )
        return result.model_copy(deep=True)


class MockAudioObservationExtractor:
    def __init__(
        self,
        observations: list[ObservationProposal] | None = None,
    ) -> None:
        self.observations = observations or []
        self.call_count = 0
        self.last_source_evidence_id: UUID | None = None

    def extract_observations(
        self,
        transcription: AudioTranscriptionResult,
        *,
        source_evidence_id: UUID,
    ) -> AudioObservationResult:
        self.call_count += 1
        self.last_source_evidence_id = source_evidence_id
        validated_transcription = AudioTranscriptionResult.model_validate(
            transcription.model_dump()
        )
        if validated_transcription.source_evidence_id != source_evidence_id:
            raise ValueError(
                "Transcription source evidence ID must match the requested source."
            )
        return AudioObservationResult(
            source_evidence_id=source_evidence_id,
            observations=_copy_observations_with_provenance(
                self.observations,
                source_evidence_id=source_evidence_id,
                modality=ExtractionModality.AUDIO,
            ),
        )


class MockImageObservationProvider:
    def __init__(
        self,
        result: VisualExtractionResult | None = None,
    ) -> None:
        self.result = result
        self.call_count = 0
        self.last_source_evidence_id: UUID | None = None
        self.last_mime_type: str | None = None

    def extract_observations(
        self,
        source: BinaryIO,
        *,
        source_evidence_id: UUID,
        mime_type: str,
    ) -> VisualExtractionResult:
        self.call_count += 1
        self.last_source_evidence_id = source_evidence_id
        self.last_mime_type = mime_type
        if self.result is None:
            return VisualExtractionResult(
                source_evidence_id=source_evidence_id,
                uncertainties=[
                    ExtractionUncertainty(
                        code=ExtractionUncertaintyCode.IMAGE_AMBIGUOUS,
                        message="No mock visual observations were configured.",
                    )
                ],
            )

        result = VisualExtractionResult.model_validate(self.result.model_dump())
        if result.source_evidence_id != source_evidence_id:
            raise ValueError(
                "Visual result source evidence ID must match the requested source."
            )
        return result.model_copy(
            update={
                "observations": _copy_observations_with_provenance(
                    result.observations,
                    source_evidence_id=source_evidence_id,
                    modality=ExtractionModality.IMAGE,
                )
            },
            deep=True,
        )
