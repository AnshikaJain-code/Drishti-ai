from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.models.evidence import Evidence
from app.models.enums import ObservationReviewStatus
from app.models.evidence_relationship import EvidenceRelationship
from app.models.observation import Observation

from app.extraction.interfaces import (
    AudioObservationExtractor,
    AudioTranscriptionProvider,
    ImageObservationProvider,
)
from app.extraction.schemas import (
    AudioTranscriptionResult,
    ExtractionModality,
    ExtractionRequest,
    ExtractionResponse,
    ExtractionUncertainty,
    ObservationProposal,
    VisualExtractionResult,
)
from app.models.enums import EvidenceType
from app.storage.local import LocalEvidenceStorage


class ExtractionRequestError(ValueError):
    """The extraction request contains unsupported evidence."""


class ExtractionEvidenceNotFoundError(LookupError):
    """One or more requested evidence records do not exist for the task."""


class ExtractionService:
    """Coordinate audio/image extraction and persist proposed observations."""

    def __init__(
        self,
        db: Session,
        storage: LocalEvidenceStorage,
        audio_transcriber: AudioTranscriptionProvider,
        audio_extractor: AudioObservationExtractor,
        image_provider: ImageObservationProvider,
    ) -> None:
        self.db = db
        self.storage = storage
        self.audio_transcriber = audio_transcriber
        self.audio_extractor = audio_extractor
        self.image_provider = image_provider

    def extract(self, request: ExtractionRequest) -> ExtractionResponse:
        evidence_records = self._load_evidence(request)

        audio_records = [
            item for item in evidence_records
            if item.evidence_type == EvidenceType.AUDIO
        ]
        image_records = [
            item for item in evidence_records
            if item.evidence_type == EvidenceType.IMAGE
        ]

        if len(audio_records) + len(image_records) != len(evidence_records):
            raise ExtractionRequestError(
                "Only audio and image evidence can be processed."
            )

        if len(audio_records) > 1 or len(image_records) > 1:
            raise ExtractionRequestError(
                "A request can contain at most one audio and one image file."
            )

        proposals: list[ObservationProposal] = []
        uncertainties: list[ExtractionUncertainty] = []

        transcription_result = None
        visual_result = None

        if audio_records:
            (
                transcription_result,
                audio_proposals,
                audio_uncertainties,
            ) = self._process_audio(audio_records[0])

            proposals.extend(audio_proposals)
            uncertainties.extend(audio_uncertainties)

        if image_records:
            visual_result = self._process_image(image_records[0])
            proposals.extend(visual_result.observations)
            uncertainties.extend(visual_result.uncertainties)

        return ExtractionResponse(
            task_id=request.task_id,
            evidence_ids=request.evidence_ids,
            proposed_observations=proposals,
            audio_transcription=transcription_result,
            visual_extraction=visual_result,
            uncertainties=uncertainties,
        )


    def persist_proposals(
        self,
        request: ExtractionRequest,
        response: ExtractionResponse,
    ) -> list[Observation]:
        """Persist proposed observations and provenance links atomically."""

        if response.task_id != request.task_id:
            raise ValueError("Extraction response task ID does not match request.")

        if response.evidence_ids != request.evidence_ids:
            raise ValueError("Extraction response evidence IDs do not match request.")

        evidence_records = self._load_evidence(request)
        evidence_by_id = {item.id: item for item in evidence_records}
        requested_ids = set(request.evidence_ids)

        observations: list[Observation] = []
        relationships: list[EvidenceRelationship] = []

        try:
            for proposal in response.proposed_observations:
                proposal = ObservationProposal.model_validate(
                    proposal.model_dump()
                )
                source_ids = {
                    reference.evidence_id
                    for reference in proposal.source_references
                }

                if not source_ids or not source_ids.issubset(requested_ids):
                    raise ValueError(
                        "Observation contains evidence outside the extraction request."
                    )

                if any(
                    reference.evidence_id not in evidence_by_id
                    for reference in proposal.source_references
                ):
                    raise ValueError("Observation references unknown evidence.")

                if proposal.review_status != "proposed":
                    raise ValueError(
                        "Only proposed observations can be persisted."
                    )

                observation_id = uuid4()

                observation = Observation(
                    id=observation_id,
                    task_id=request.task_id,
                    evidence_id=(
                        next(iter(source_ids))
                        if len(source_ids) == 1
                        else None
                    ),
                    observation_type=proposal.observation_type,
                    extracted_value=proposal.extracted_value,
                    confidence=proposal.confidence,
                    extraction_source="ai_extraction",
                    review_status=ObservationReviewStatus.PROPOSED,
                    extraction_metadata={
                        "explanation": proposal.explanation,
                        "uncertainty_notes": proposal.uncertainty_notes,
                        "source_modalities": sorted({
                            reference.modality.value
                            for reference in proposal.source_references
                        }),
                    },
                )

                observations.append(observation)

                for reference in proposal.source_references:
                    metadata = {
                        "modality": reference.modality.value,
                    }

                    if reference.audio_start_seconds is not None:
                        metadata["audio_start_seconds"] = (
                            reference.audio_start_seconds
                        )
                        metadata["audio_end_seconds"] = (
                            reference.audio_end_seconds
                        )

                    if reference.image_region is not None:
                        metadata["image_region"] = (
                            reference.image_region.model_dump(mode="json")
                        )

                    if reference.supporting_excerpt is not None:
                        metadata["supporting_excerpt"] = (
                            reference.supporting_excerpt
                        )

                    relationships.append(
                        EvidenceRelationship(
                            source_evidence_id=reference.evidence_id,
                            target_observation_id=observation_id,
                            relationship_type="supports",
                            relationship_metadata=metadata,
                        )
                    )

            self.db.add_all(observations)
            self.db.add_all(relationships)

            self.db.flush()
            self.db.commit()

            return observations

        except Exception:
            self.db.rollback()
            raise


    def _load_evidence(
        self,
        request: ExtractionRequest,
    ) -> list[Evidence]:
        records = (
            self.db.query(Evidence)
            .filter(
                Evidence.task_id == request.task_id,
                Evidence.id.in_(request.evidence_ids),
            )
            .all()
        )

        records_by_id = {record.id: record for record in records}

        if len(records_by_id) != len(request.evidence_ids):
            raise ExtractionEvidenceNotFoundError(
                "One or more evidence records were not found for this task."
            )

        return [
            records_by_id[evidence_id]
            for evidence_id in request.evidence_ids
        ]

    def _process_audio(
        self,
        evidence: Evidence,
    ) -> tuple[
        AudioTranscriptionResult,
        list[ObservationProposal],
        list[ExtractionUncertainty],
    ]:
        if not evidence.mime_type:
            raise ExtractionRequestError(
                "Audio evidence is missing its MIME type."
            )

        with self.storage.open(evidence.file_path) as source:
            transcription = self.audio_transcriber.transcribe(
                source,
                source_evidence_id=evidence.id,
                mime_type=evidence.mime_type,
            )

        self._validate_audio_transcription(evidence.id, transcription)

        observation_result = self.audio_extractor.extract_observations(
            transcription,
            source_evidence_id=evidence.id,
        )

        if observation_result.source_evidence_id != evidence.id:
            raise RuntimeError(
                "Audio extractor returned an incorrect evidence ID."
            )

        self._validate_proposals(
            observation_result.observations,
            evidence_id=evidence.id,
            modality=ExtractionModality.AUDIO,
        )

        self._validate_uncertainties(
            observation_result.uncertainties,
            evidence.id,
        )

        uncertainties = (
            list(transcription.uncertainties)
            + list(observation_result.uncertainties)
        )

        return (
            transcription,
            observation_result.observations,
            uncertainties,
        )

    def _process_image(
        self,
        evidence: Evidence,
    ) -> VisualExtractionResult:
        if not evidence.mime_type:
            raise ExtractionRequestError(
                "Image evidence is missing its MIME type."
            )

        with self.storage.open(evidence.file_path) as source:
            result = self.image_provider.extract_observations(
                source,
                source_evidence_id=evidence.id,
                mime_type=evidence.mime_type,
            )

        if result.source_evidence_id != evidence.id:
            raise RuntimeError(
                "Image provider returned an incorrect evidence ID."
            )

        self._validate_proposals(
            result.observations,
            evidence_id=evidence.id,
            modality=ExtractionModality.IMAGE,
        )

        self._validate_uncertainties(
            result.uncertainties,
            evidence.id,
        )

        return result

    @staticmethod
    def _validate_audio_transcription(
        evidence_id: UUID,
        transcription: AudioTranscriptionResult,
    ) -> None:
        if transcription.source_evidence_id != evidence_id:
            raise RuntimeError(
                "Audio transcription returned an incorrect evidence ID."
            )

        ExtractionService._validate_uncertainties(
            transcription.uncertainties,
            evidence_id,
        )

    @staticmethod
    def _validate_proposals(
        proposals: list[ObservationProposal],
        *,
        evidence_id: UUID,
        modality: ExtractionModality,
    ) -> None:
        for proposal in proposals:
            if proposal.review_status != "proposed":
                raise RuntimeError(
                    "Extracted observations must remain proposed."
                )

            if not proposal.source_references:
                raise RuntimeError(
                    "An observation must have source provenance."
                )

            for reference in proposal.source_references:
                if reference.evidence_id != evidence_id:
                    raise RuntimeError(
                        "Observation references incorrect source evidence."
                    )

                if reference.modality != modality:
                    raise RuntimeError(
                        "Observation contains incorrect source modality."
                    )
                if (
                    modality is ExtractionModality.IMAGE
                    and reference.image_region is None
                ):
                    raise RuntimeError(
                        "Image observations must include normalized "
                        "image-region provenance."
                    )

    @staticmethod
    def _validate_uncertainties(
        uncertainties: list[ExtractionUncertainty],
        evidence_id: UUID,
    ) -> None:
        for uncertainty in uncertainties:
            if any(
                source_id != evidence_id
                for source_id in uncertainty.source_evidence_ids
            ):
                raise RuntimeError(
                    "Uncertainty references incorrect source evidence."
                )
