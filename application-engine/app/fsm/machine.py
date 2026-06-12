import logging
from enum import Enum

logger = logging.getLogger(__name__)


class ApplicationStatus(str, Enum):
    DRAFT = "DRAFT"
    SUBMITTED = "SUBMITTED"
    UNDER_REVIEW = "UNDER_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    INFO_REQUIRED = "INFO_REQUIRED"


class WorkflowTransitionValidator:
    """
    Validates state transitions for E-Service Applications.
    """
    TRANSITIONS = {
        ApplicationStatus.DRAFT: {ApplicationStatus.SUBMITTED},
        ApplicationStatus.SUBMITTED: {ApplicationStatus.UNDER_REVIEW},
        ApplicationStatus.UNDER_REVIEW: {
            ApplicationStatus.APPROVED,
            ApplicationStatus.REJECTED,
            ApplicationStatus.INFO_REQUIRED
        },
        ApplicationStatus.INFO_REQUIRED: {ApplicationStatus.SUBMITTED},
        ApplicationStatus.APPROVED: set(),  # Final state
        ApplicationStatus.REJECTED: set(),  # Final state
    }

    @classmethod
    def can_transition(cls, from_status: str, to_status: str) -> bool:
        """Check if transition from state to state is allowed."""
        try:
            from_state = ApplicationStatus(from_status)
            to_state = ApplicationStatus(to_status)
            allowed = to_state in cls.TRANSITIONS.get(from_state, set())
            return allowed
        except ValueError:
            return False
