"""Provider-independent multimodal extraction contracts and test adapters."""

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
    ExtractionUncertainty,
    ExtractionUncertaintyCode,
    ImageRegion,
    ObservationProposal,
    SourceReference,
    VisualExtractionResult,
)

__all__ = [
    "AudioObservationExtractor",
    "AudioObservationResult",
    "AudioTranscriptionProvider",
    "AudioTranscriptionResult",
    "AudioTranscriptionSegment",
    "ExtractionModality",
    "ExtractionRequest",
    "ExtractionResponse",
    "ExtractionUncertainty",
    "ExtractionUncertaintyCode",
    "ImageObservationProvider",
    "ImageRegion",
    "MockAudioObservationExtractor",
    "MockAudioTranscriptionProvider",
    "MockImageObservationProvider",
    "ObservationProposal",
    "SourceReference",
    "VisualExtractionResult",
]
