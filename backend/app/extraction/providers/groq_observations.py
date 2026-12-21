
import json
from uuid import UUID

from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    Groq,
)

from app.core.config import settings
from app.extraction.schemas import (
    AudioObservationResult,
    AudioTranscriptionResult,
    ExtractionModality,
    ExtractionUncertainty,
    ExtractionUncertaintyCode,
    ObservationProposal,
    SourceReference,
)


class GroqAudioObservationExtractor:
    """Extract proposed observations from timestamped audio transcripts."""

    _SYSTEM_PROMPT = """
You extract factual observations from worker task transcripts.

Return a JSON object with one key: observations.

Each observation must contain:
- observation_type: short category
- extracted_value: a JSON value
- confidence: number between 0 and 1, or null
- segment_indices: indices of the transcript segments supporting it
- supporting_excerpt: exact excerpt from those segments
- explanation: concise explanation, or null
- uncertainty_notes: list of uncertainty notes

Rules:
1. Use only information explicitly stated in the transcript.
2. Never invent measurements, events, identities, or facts.
3. Every observation must cite at least one valid segment index.
4. Do not generate timestamps or evidence IDs.
5. Preserve uncertainty and ambiguity.
6. Do not treat assumptions as verified facts.
7. Return an empty observations list if no reliable observation can be extracted.
8. Return valid JSON only.
"""

    def __init__(
        self,
        client: Groq | None = None,
        model: str | None = None,
    ) -> None:
        self._client = client
        self._model = model or settings.groq_observation_model

    def extract_observations(
        self,
        transcription: AudioTranscriptionResult,
        *,
        source_evidence_id: UUID,
    ) -> AudioObservationResult:
        if transcription.source_evidence_id != source_evidence_id:
            raise ValueError("Transcription evidence ID does not match source.")

        if not transcription.transcript.strip():
            return self._unavailable(
                source_evidence_id,
                "No usable transcript was available for observation extraction.",
                ExtractionUncertaintyCode.TRANSCRIPTION_UNAVAILABLE,
            )

        if self._client is None:
            if settings.groq_api_key is None:
                return self._unavailable(
                    source_evidence_id,
                    "Groq API credentials are not configured.",
                )

            self._client = Groq(
                api_key=settings.groq_api_key.get_secret_value()
            )

        segments = [
            {
                "index": index,
                "start_seconds": segment.start_seconds,
                "end_seconds": segment.end_seconds,
                "text": segment.text,
            }
            for index, segment in enumerate(transcription.segments)
        ]

        if not segments:
            segments = [
                {
                    "index": 0,
                    "start_seconds": None,
                    "end_seconds": None,
                    "text": transcription.transcript,
                }
            ]

        try:
            response = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {
                        "role": "system",
                        "content": self._SYSTEM_PROMPT,
                    },
                    {
                        "role": "user",
                        "content": json.dumps(
                            {
                                "transcript": transcription.transcript,
                                "segments": segments,
                            }
                        ),
                    },
                ],
                response_format={"type": "json_object"},
                temperature=0.0,
            )

            content = response.choices[0].message.content
            payload = json.loads(content)

        except (APIConnectionError, APITimeoutError):
            return self._unavailable(
                source_evidence_id,
                "Groq observation service is temporarily unreachable.",
            )
        except APIStatusError:
            return self._unavailable(
                source_evidence_id,
                "Groq rejected the observation extraction request.",
            )
        except (ValueError, TypeError, AttributeError, IndexError):
            return self._unavailable(
                source_evidence_id,
                "Groq returned an invalid observation response.",
            )

        if not isinstance(payload, dict):
            return self._invalid_response(source_evidence_id)

        raw_observations = payload.get("observations")
        if not isinstance(raw_observations, list):
            return self._invalid_response(source_evidence_id)

        proposals = []
        uncertainties = []

        for raw in raw_observations:
            try:
                if not isinstance(raw, dict):
                    raise ValueError("Observation must be a JSON object.")

                indices = raw.get("segment_indices")

                if (
                    not isinstance(indices, list)
                    or not indices
                    or any(
                        isinstance(index, bool)
                        or not isinstance(index, int)
                        for index in indices
                    )
                    or len(set(indices)) != len(indices)
                ):
                    raise ValueError("Invalid supporting segment indices.")

                if any(index < 0 or index >= len(segments) for index in indices):
                    raise ValueError("Supporting segment index is out of range.")

                references = []

                for index in indices:
                    segment = segments[index]
                    references.append(
                        SourceReference(
                            evidence_id=source_evidence_id,
                            modality=ExtractionModality.AUDIO,
                            audio_start_seconds=segment["start_seconds"],
                            audio_end_seconds=segment["end_seconds"],
                            supporting_excerpt=segment["text"],
                        )
                    )

                proposal_data = {
                    key: value
                    for key, value in raw.items()
                    if key not in {
                        "segment_indices",
                        "supporting_excerpt",
                    }
                }

                proposal_data["source_references"] = references
                proposal_data["review_status"] = "proposed"

                proposals.append(
                    ObservationProposal.model_validate(proposal_data)
                )

            except (ValueError, TypeError, KeyError):
                uncertainties.append(
                    ExtractionUncertainty(
                        code=ExtractionUncertaintyCode.AUDIO_UNCLEAR,
                        message=(
                            "An observation was omitted because its "
                            "supporting transcript provenance was invalid."
                        ),
                        source_evidence_ids=[source_evidence_id],
                    )
                )

        return AudioObservationResult(
            source_evidence_id=source_evidence_id,
            observations=proposals,
            uncertainties=uncertainties,
        )

    @staticmethod
    def _unavailable(
        source_evidence_id: UUID,
        message: str,
        code: ExtractionUncertaintyCode = (
            ExtractionUncertaintyCode.PROVIDER_UNAVAILABLE
        ),
    ) -> AudioObservationResult:
        return AudioObservationResult(
            source_evidence_id=source_evidence_id,
            uncertainties=[
                ExtractionUncertainty(
                    code=code,
                    message=message,
                    source_evidence_ids=[source_evidence_id],
                )
            ],
        )

    @staticmethod
    def _invalid_response(
        source_evidence_id: UUID,
    ) -> AudioObservationResult:
        return GroqAudioObservationExtractor._unavailable(
            source_evidence_id,
            "Groq returned an invalid observation structure.",
            ExtractionUncertaintyCode.AUDIO_UNCLEAR,
        )
