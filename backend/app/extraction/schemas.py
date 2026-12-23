from enum import Enum
from typing import Literal
from uuid import UUID

from pydantic import Field, JsonValue, model_validator

from app.schemas.common import InputSchema


class ExtractionModality(str, Enum):
    AUDIO = "audio"
    IMAGE = "image"


class ExtractionUncertaintyCode(str, Enum):
    AUDIO_UNCLEAR = "audio_unclear"
    IMAGE_AMBIGUOUS = "image_ambiguous"
    LOW_CONFIDENCE = "low_confidence"
    CONFLICTING_SOURCES = "conflicting_sources"
    INSUFFICIENT_INFORMATION = "insufficient_information"
    PROVIDER_UNAVAILABLE = "provider_unavailable"
    TRANSCRIPTION_UNAVAILABLE = "transcription_unavailable"


class ImageRegion(InputSchema):
    """Normalized image region coordinates in the inclusive 0..1 range."""

    x: float = Field(ge=0.0, le=1.0)
    y: float = Field(ge=0.0, le=1.0)
    width: float = Field(gt=0.0, le=1.0)
    height: float = Field(gt=0.0, le=1.0)

    @model_validator(mode="after")
    def region_fits_image(self) -> "ImageRegion":
        if self.x + self.width > 1.0 or self.y + self.height > 1.0:
            raise ValueError(
                "A normalized image region must fit within image bounds "
                "(x + width <= 1 and y + height <= 1)."
            )
        return self


class SourceReference(InputSchema):
    evidence_id: UUID
    modality: ExtractionModality
    audio_start_seconds: float | None = Field(default=None, ge=0.0)
    audio_end_seconds: float | None = Field(default=None, gt=0.0)
    image_region: ImageRegion | None = None
    supporting_excerpt: str | None = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def location_matches_modality(self) -> "SourceReference":
        has_audio_start = self.audio_start_seconds is not None
        has_audio_end = self.audio_end_seconds is not None

        if has_audio_start != has_audio_end:
            raise ValueError("Audio source times must include both start and end.")
        if has_audio_start and self.audio_end_seconds <= self.audio_start_seconds:
            raise ValueError("Audio source end time must be after its start time.")

        if self.modality is ExtractionModality.AUDIO:
            if self.image_region is not None:
                raise ValueError("Audio sources cannot include an image region.")
        else:
            if has_audio_start:
                raise ValueError("Image sources cannot include audio timestamps.")
            if self.image_region is None:
                raise ValueError(
                    "Image sources must include a normalized image region."
                )
        return self


class ExtractionUncertainty(InputSchema):
    code: ExtractionUncertaintyCode
    message: str = Field(min_length=1, max_length=1000)
    source_evidence_ids: list[UUID] = Field(default_factory=list)

    @model_validator(mode="after")
    def evidence_ids_are_unique(self) -> "ExtractionUncertainty":
        if len(set(self.source_evidence_ids)) != len(self.source_evidence_ids):
            raise ValueError("Uncertainty source evidence IDs must be unique.")
        return self


class AudioTranscriptionSegment(InputSchema):
    start_seconds: float = Field(ge=0.0)
    end_seconds: float = Field(gt=0.0)
    text: str = Field(min_length=1, max_length=4000)

    @model_validator(mode="after")
    def segment_has_positive_duration(self) -> "AudioTranscriptionSegment":
        if self.end_seconds <= self.start_seconds:
            raise ValueError("Audio segment end time must be after its start time.")
        return self


class ObservationProposal(InputSchema):
    observation_type: str = Field(min_length=1, max_length=255)
    extracted_value: JsonValue
    confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    source_references: list[SourceReference] = Field(min_length=1)
    explanation: str | None = Field(default=None, max_length=2000)
    uncertainty_notes: list[str] = Field(default_factory=list)
    review_status: Literal["proposed"] = "proposed"

    @model_validator(mode="after")
    def source_references_are_unique(self) -> "ObservationProposal":
        for index, reference in enumerate(self.source_references):
            if reference in self.source_references[:index]:
                raise ValueError("Observation source references must be unique.")
        return self


def _validate_observation_provenance(
    observations: list[ObservationProposal],
    *,
    source_evidence_id: UUID,
    modality: ExtractionModality,
) -> None:
    for observation in observations:
        for reference in observation.source_references:
            if reference.evidence_id != source_evidence_id:
                raise ValueError(
                    "Observation source evidence ID must match the result source."
                )
            if reference.modality is not modality:
                raise ValueError(
                    f"Observation sources must use the {modality.value} modality."
                )


class AudioTranscriptionResult(InputSchema):
    source_evidence_id: UUID
    transcript: str
    segments: list[AudioTranscriptionSegment] = Field(default_factory=list)
    uncertainties: list[ExtractionUncertainty] = Field(default_factory=list)


class AudioObservationResult(InputSchema):
    source_evidence_id: UUID
    observations: list[ObservationProposal] = Field(default_factory=list)
    uncertainties: list[ExtractionUncertainty] = Field(default_factory=list)

    @model_validator(mode="after")
    def observations_match_audio_source(self) -> "AudioObservationResult":
        _validate_observation_provenance(
            self.observations,
            source_evidence_id=self.source_evidence_id,
            modality=ExtractionModality.AUDIO,
        )
        return self


class VisualExtractionResult(InputSchema):
    source_evidence_id: UUID
    observations: list[ObservationProposal] = Field(default_factory=list)
    uncertainties: list[ExtractionUncertainty] = Field(default_factory=list)

    @model_validator(mode="after")
    def observations_match_image_source(self) -> "VisualExtractionResult":
        _validate_observation_provenance(
            self.observations,
            source_evidence_id=self.source_evidence_id,
            modality=ExtractionModality.IMAGE,
        )
        return self


class ExtractionRequest(InputSchema):
    """One evidence item, or one paired audio and image request."""

    task_id: UUID
    evidence_ids: list[UUID] = Field(min_length=1, max_length=2)

    @model_validator(mode="after")
    def evidence_ids_are_unique(self) -> "ExtractionRequest":
        if len(set(self.evidence_ids)) != len(self.evidence_ids):
            raise ValueError("Evidence IDs must be unique.")
        return self


class ExtractionResponse(InputSchema):
    task_id: UUID
    evidence_ids: list[UUID] = Field(min_length=1, max_length=2)
    proposed_observations: list[ObservationProposal] = Field(default_factory=list)
    audio_transcription: AudioTranscriptionResult | None = None
    visual_extraction: VisualExtractionResult | None = None
    uncertainties: list[ExtractionUncertainty] = Field(default_factory=list)

    @model_validator(mode="after")
    def proposal_sources_are_included(self) -> "ExtractionResponse":
        evidence_ids = set(self.evidence_ids)
        if len(evidence_ids) != len(self.evidence_ids):
            raise ValueError("Response evidence IDs must be unique.")
        for result in (self.audio_transcription, self.visual_extraction):
            if result is not None and result.source_evidence_id not in evidence_ids:
                raise ValueError(
                    "Modality results must identify a processed evidence ID."
                )
        if any(
            reference.evidence_id not in evidence_ids
            for proposal in self.proposed_observations
            for reference in proposal.source_references
        ):
            raise ValueError(
                "Observation sources must be included in response evidence IDs."
            )
        return self
