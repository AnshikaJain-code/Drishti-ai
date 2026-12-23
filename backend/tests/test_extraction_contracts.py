from io import BytesIO
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.extraction.interfaces import (
    AudioObservationExtractor,
    AudioTranscriptionProvider,
    ImageObservationProvider,
)
from app.extraction.mocks import (
    MockAudioObservationExtractor,
    MockAudioTranscriptionProvider,
    MockImageObservationProvider,
)
from app.extraction.schemas import (
    AudioObservationResult,
    AudioTranscriptionResult,
    AudioTranscriptionSegment,
    ExtractionModality,
    ExtractionRequest,
    ExtractionResponse,
    ExtractionUncertaintyCode,
    ImageRegion,
    ObservationProposal,
    SourceReference,
    VisualExtractionResult,
)


def audio_source(evidence_id=None, **location: object) -> SourceReference:
    return SourceReference(
        evidence_id=evidence_id or uuid4(),
        modality=ExtractionModality.AUDIO,
        **location,
    )


def image_source(evidence_id=None, **location: object) -> SourceReference:
    location.setdefault(
        "image_region",
        {"x": 0.1, "y": 0.1, "width": 0.2, "height": 0.2},
    )
    return SourceReference(
        evidence_id=evidence_id or uuid4(),
        modality=ExtractionModality.IMAGE,
        **location,
    )


def test_extraction_request_accepts_one_or_two_unique_evidence_ids() -> None:
    task_id = uuid4()
    audio_id = uuid4()
    image_id = uuid4()

    single = ExtractionRequest(task_id=task_id, evidence_ids=[audio_id])
    combined = ExtractionRequest(
        task_id=task_id,
        evidence_ids=[audio_id, image_id],
    )

    assert single.evidence_ids == [audio_id]
    assert combined.evidence_ids == [audio_id, image_id]


@pytest.mark.parametrize(
    "evidence_ids",
    [
        [],
        [uuid4(), uuid4(), uuid4()],
    ],
)
def test_extraction_request_rejects_empty_or_oversized_evidence_lists(
    evidence_ids: list[object],
) -> None:
    with pytest.raises(ValidationError):
        ExtractionRequest(task_id=uuid4(), evidence_ids=evidence_ids)


def test_extraction_request_rejects_duplicate_evidence_ids() -> None:
    evidence_id = uuid4()

    with pytest.raises(ValidationError, match="Evidence IDs must be unique"):
        ExtractionRequest(
            task_id=uuid4(),
            evidence_ids=[evidence_id, evidence_id],
        )


def test_source_reference_validates_audio_ranges_and_keeps_missing_location() -> None:
    evidence_id = uuid4()

    unknown_location = audio_source(evidence_id)
    timed = audio_source(
        evidence_id,
        audio_start_seconds=1.25,
        audio_end_seconds=2.5,
    )

    assert unknown_location.audio_start_seconds is None
    assert timed.audio_start_seconds == 1.25
    assert timed.audio_end_seconds == 2.5


@pytest.mark.parametrize(
    "location",
    [
        {"audio_start_seconds": 1.0},
        {"audio_start_seconds": 2.0, "audio_end_seconds": 1.0},
        {"image_region": {"x": 0.1, "y": 0.1, "width": 0.2, "height": 0.2}},
    ],
)
def test_audio_source_rejects_invalid_or_wrong_modality_locations(
    location: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        audio_source(**location)


def test_image_source_validates_normalized_region_bounds() -> None:
    reference = image_source(
        image_region={"x": 0.1, "y": 0.2, "width": 0.5, "height": 0.4}
    )

    assert reference.image_region == ImageRegion(
        x=0.1,
        y=0.2,
        width=0.5,
        height=0.4,
    )
    with pytest.raises(ValidationError):
        image_source(
            image_region={
                "x": 0.8,
                "y": 0.2,
                "width": 0.3,
                "height": 0.2,
            }
        )


def test_source_reference_rejects_audio_locations_for_image_modality() -> None:
    with pytest.raises(ValidationError):
        image_source(audio_start_seconds=0.0, audio_end_seconds=1.0)

    with pytest.raises(
        ValidationError,
        match="Image sources must include a normalized image region",
    ):
        SourceReference(
            evidence_id=uuid4(),
            modality=ExtractionModality.IMAGE,
        )


@pytest.mark.parametrize(
    "location",
    [
        {"audio_start_seconds": -0.1, "audio_end_seconds": 1.0},
        {"audio_start_seconds": 0.0, "audio_end_seconds": 0.0},
        {"audio_start_seconds": 1.0, "audio_end_seconds": float("nan")},
    ],
)
def test_audio_source_rejects_invalid_timestamps(
    location: dict[str, object],
) -> None:
    with pytest.raises(ValidationError):
        audio_source(**location)


@pytest.mark.parametrize(
    "region",
    [
        {"x": -0.1, "y": 0.1, "width": 0.2, "height": 0.2},
        {"x": 0.1, "y": 1.1, "width": 0.2, "height": 0.2},
        {"x": 0.1, "y": 0.1, "width": 0.0, "height": 0.2},
    ],
)
def test_image_source_rejects_invalid_coordinates(
    region: dict[str, float],
) -> None:
    with pytest.raises(ValidationError):
        image_source(image_region=region)


def test_transcription_segments_and_observation_confidence_are_validated() -> None:
    segment = AudioTranscriptionSegment(
        start_seconds=0.0,
        end_seconds=1.5,
        text="The panel is closed.",
    )
    proposal = ObservationProposal(
        observation_type="panel_state",
        extracted_value={"state": "closed"},
        source_references=[audio_source()],
    )

    assert segment.end_seconds == 1.5
    assert proposal.confidence is None
    assert proposal.review_status == "proposed"

    with pytest.raises(ValidationError):
        AudioTranscriptionSegment(
            start_seconds=3.0,
            end_seconds=2.0,
            text="Invalid time range",
        )
    with pytest.raises(ValidationError):
        ObservationProposal(
            observation_type="panel_state",
            extracted_value={"state": "closed"},
            confidence=1.1,
            source_references=[audio_source()],
        )


def test_mock_audio_adapters_are_deterministic_and_do_not_consume_stream() -> None:
    evidence_id = uuid4()
    stream = BytesIO(b"private audio bytes")
    transcript = AudioTranscriptionResult(
        source_evidence_id=evidence_id,
        transcript="The panel is closed.",
        segments=[
            AudioTranscriptionSegment(
                start_seconds=0.0,
                end_seconds=1.0,
                text="The panel is closed.",
            )
        ],
    )
    proposal = ObservationProposal(
        observation_type="panel_state",
        extracted_value={"state": "closed"},
        source_references=[audio_source(evidence_id)],
    )
    transcriber: AudioTranscriptionProvider = MockAudioTranscriptionProvider(
        transcript
    )
    extractor: AudioObservationExtractor = MockAudioObservationExtractor(
        [proposal]
    )

    transcribed = transcriber.transcribe(
        stream,
        source_evidence_id=evidence_id,
        mime_type="audio/wav",
    )
    observations = extractor.extract_observations(
        transcribed,
        source_evidence_id=evidence_id,
    )

    assert transcribed.transcript == transcript.transcript
    assert transcribed.source_evidence_id == evidence_id
    assert observations.source_evidence_id == evidence_id
    assert observations.observations[0].source_references[0].evidence_id == evidence_id
    assert isinstance(transcriber, MockAudioTranscriptionProvider)
    assert isinstance(extractor, MockAudioObservationExtractor)
    assert transcriber.call_count == extractor.call_count == 1
    assert stream.tell() == 0


def test_mock_defaults_report_uncertainty_instead_of_inventing_observations() -> None:
    transcriber = MockAudioTranscriptionProvider()
    image_provider: ImageObservationProvider = MockImageObservationProvider()
    stream = BytesIO(b"private image bytes")

    transcription = transcriber.transcribe(
        BytesIO(b""),
        source_evidence_id=uuid4(),
        mime_type="audio/mpeg",
    )
    visual = image_provider.extract_observations(
        stream,
        source_evidence_id=uuid4(),
        mime_type="image/jpeg",
    )

    assert transcription.transcript == ""
    assert transcription.source_evidence_id is not None
    assert transcription.uncertainties[0].code is (
        ExtractionUncertaintyCode.TRANSCRIPTION_UNAVAILABLE
    )
    assert visual.observations == []
    assert visual.uncertainties[0].code is ExtractionUncertaintyCode.IMAGE_AMBIGUOUS
    assert isinstance(image_provider, MockImageObservationProvider)
    assert stream.tell() == 0


def test_mock_image_provider_returns_a_validated_copy() -> None:
    evidence_id = uuid4()
    expected = VisualExtractionResult(
        source_evidence_id=evidence_id,
        observations=[
            ObservationProposal(
                observation_type="label_visibility",
                extracted_value={"visible": True},
                source_references=[
                    image_source(
                        evidence_id,
                        image_region={
                            "x": 0.2,
                            "y": 0.2,
                            "width": 0.3,
                            "height": 0.2,
                        },
                    )
                ],
            )
        ]
    )
    provider = MockImageObservationProvider(expected)

    actual = provider.extract_observations(
        BytesIO(b"image bytes"),
        source_evidence_id=evidence_id,
        mime_type="image/png",
    )

    assert actual == expected
    assert actual is not expected
    assert actual.source_evidence_id == evidence_id
    assert provider.last_source_evidence_id == evidence_id
    assert provider.last_mime_type == "image/png"
    assert provider.call_count == 1


def test_extraction_response_requires_every_result_source_to_be_requested() -> None:
    task_id = uuid4()
    evidence_id = uuid4()
    other_evidence_id = uuid4()
    transcription = AudioTranscriptionResult(
        source_evidence_id=other_evidence_id,
        transcript="Panel closed.",
    )

    with pytest.raises(ValidationError, match="processed evidence ID"):
        ExtractionResponse(
            task_id=task_id,
            evidence_ids=[evidence_id],
            audio_transcription=transcription,
        )


def test_result_source_identity_is_required() -> None:
    with pytest.raises(ValidationError):
        AudioTranscriptionResult(transcript="No source ID")
    with pytest.raises(ValidationError):
        VisualExtractionResult()


def test_audio_extractor_rejects_observation_from_another_evidence_id() -> None:
    evidence_id = uuid4()
    unrelated_id = uuid4()
    extractor = MockAudioObservationExtractor(
        [
            ObservationProposal(
                observation_type="panel_state",
                extracted_value={"state": "closed"},
                source_references=[audio_source(unrelated_id)],
            )
        ]
    )

    with pytest.raises(ValueError, match="source evidence ID"):
        extractor.extract_observations(
            AudioTranscriptionResult(
                source_evidence_id=evidence_id,
                transcript="The panel is closed.",
            ),
            source_evidence_id=evidence_id,
        )


def test_audio_extractor_rejects_image_provenance() -> None:
    evidence_id = uuid4()
    extractor = MockAudioObservationExtractor(
        [
            ObservationProposal(
                observation_type="panel_state",
                extracted_value={"state": "closed"},
                source_references=[image_source(evidence_id)],
            )
        ]
    )

    with pytest.raises(ValueError, match="audio modality"):
        extractor.extract_observations(
            AudioTranscriptionResult(
                source_evidence_id=evidence_id,
                transcript="The panel is closed.",
            ),
            source_evidence_id=evidence_id,
        )


def test_audio_observation_result_enforces_source_provenance() -> None:
    evidence_id = uuid4()
    with pytest.raises(ValidationError, match="audio modality"):
        AudioObservationResult(
            source_evidence_id=evidence_id,
            observations=[
                ObservationProposal(
                    observation_type="panel_state",
                    extracted_value={"state": "closed"},
                    source_references=[image_source(evidence_id)],
                )
            ],
        )


def test_image_provider_rejects_observation_from_another_evidence_id() -> None:
    evidence_id = uuid4()
    unrelated_id = uuid4()
    invalid_result = VisualExtractionResult.model_construct(
        source_evidence_id=evidence_id,
        observations=[
            ObservationProposal(
                observation_type="label_visibility",
                extracted_value={"visible": True},
                source_references=[image_source(unrelated_id)],
            )
        ],
        uncertainties=[],
    )
    provider = MockImageObservationProvider(invalid_result)

    with pytest.raises(ValueError, match="source evidence ID"):
        provider.extract_observations(
            BytesIO(b"image bytes"),
            source_evidence_id=evidence_id,
            mime_type="image/png",
        )


def test_image_provider_rejects_audio_provenance() -> None:
    evidence_id = uuid4()
    invalid_result = VisualExtractionResult.model_construct(
        source_evidence_id=evidence_id,
        observations=[
            ObservationProposal(
                observation_type="panel_state",
                extracted_value={"state": "closed"},
                source_references=[audio_source(evidence_id)],
            )
        ],
        uncertainties=[],
    )
    provider = MockImageObservationProvider(invalid_result)

    with pytest.raises(ValueError, match="image modality"):
        provider.extract_observations(
            BytesIO(b"image bytes"),
            source_evidence_id=evidence_id,
            mime_type="image/png",
        )


def test_proposal_allows_multiple_regions_from_one_image() -> None:
    evidence_id = uuid4()
    proposal = ObservationProposal(
        observation_type="label_visibility",
        extracted_value={"visible": True},
        source_references=[
            image_source(
                evidence_id,
                image_region={
                    "x": 0.1,
                    "y": 0.1,
                    "width": 0.2,
                    "height": 0.2,
                },
            ),
            image_source(
                evidence_id,
                image_region={
                    "x": 0.5,
                    "y": 0.5,
                    "width": 0.2,
                    "height": 0.2,
                },
            ),
        ],
    )
    provider = MockImageObservationProvider(
        VisualExtractionResult(
            source_evidence_id=evidence_id,
            observations=[proposal],
        )
    )

    result = provider.extract_observations(
        BytesIO(b"image bytes"),
        source_evidence_id=evidence_id,
        mime_type="image/png",
    )

    assert len(result.observations[0].source_references) == 2
    assert {
        reference.evidence_id for reference in result.observations[0].source_references
    } == {evidence_id}


def test_proposal_allows_multiple_timestamps_from_one_audio_file() -> None:
    evidence_id = uuid4()
    proposal = ObservationProposal(
        observation_type="panel_state",
        extracted_value={"state": "closed"},
        source_references=[
            audio_source(
                evidence_id,
                audio_start_seconds=1.0,
                audio_end_seconds=2.0,
            ),
            audio_source(
                evidence_id,
                audio_start_seconds=5.0,
                audio_end_seconds=6.0,
            ),
        ],
    )

    assert len(proposal.source_references) == 2


def test_proposal_rejects_duplicate_identical_source_references() -> None:
    reference = image_source(
        uuid4(),
        image_region={"x": 0.1, "y": 0.1, "width": 0.2, "height": 0.2},
    )

    with pytest.raises(ValidationError, match="source references must be unique"):
        ObservationProposal(
            observation_type="label_visibility",
            extracted_value={"visible": True},
            source_references=[reference, reference.model_copy(deep=True)],
        )


@pytest.mark.parametrize("modality", ["audio", "image"])
def test_mock_rejects_result_source_id_that_differs_from_request(
    modality: str,
) -> None:
    evidence_id = uuid4()
    unrelated_id = uuid4()
    if modality == "audio":
        provider = MockAudioTranscriptionProvider(
            AudioTranscriptionResult(
                source_evidence_id=unrelated_id,
                transcript="Transcript.",
            )
        )
        with pytest.raises(ValueError, match="source evidence ID"):
            provider.transcribe(
                BytesIO(b"audio bytes"),
                source_evidence_id=evidence_id,
                mime_type="audio/wav",
            )
    else:
        provider = MockImageObservationProvider(
            VisualExtractionResult(source_evidence_id=unrelated_id)
        )
        with pytest.raises(ValueError, match="source evidence ID"):
            provider.extract_observations(
                BytesIO(b"image bytes"),
                source_evidence_id=evidence_id,
                mime_type="image/png",
            )
