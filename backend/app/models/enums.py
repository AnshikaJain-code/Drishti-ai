from enum import Enum


class UserRole(str, Enum):
    WORKER = "worker"
    EXPERT = "expert"
    ADMIN = "admin"


class TaskStatus(str, Enum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    COMPLETED = "completed"


class EvidenceType(str, Enum):
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"
    DOCUMENT = "document"


class FindingType(str, Enum):
    MISSING_INFORMATION = "missing_information"
    CONTRADICTION = "contradiction"
    FAILED_CHECK = "failed_check"
    UNCERTAINTY = "uncertainty"


class FindingStatus(str, Enum):
    OPEN = "open"
    RESOLVED = "resolved"
    DISMISSED = "dismissed"


class RuleSeverity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class ReviewDecision(str, Enum):
    APPROVED_FOR_NEXT_STEP = "approved_for_next_step"
    NEEDS_MORE_EVIDENCE = "needs_more_evidence"
    REJECTED_FOR_REVISION = "rejected_for_revision"


class ReadinessStatus(str, Enum):
    READY_FOR_REVIEW = "ready_for_review"
    INCOMPLETE = "incomplete"
    NEEDS_RECAP = "needs_recap"

class ObservationReviewStatus(str, Enum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    NEEDS_REVISION = "needs_revision"
    NEEDS_REVIEW = "needs_review"