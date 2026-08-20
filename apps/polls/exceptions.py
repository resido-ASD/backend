class PollError(Exception):
    """Base exception for poll business errors."""


class InvalidPollQuestionError(PollError):
    """Raised when a poll question is empty or invalid."""


class InvalidPollOptionError(PollError):
    """Raised when a poll option is empty or invalid."""


class InsufficientPollOptionsError(PollError):
    """Raised when a poll has fewer than two options."""


class BuildingNotFoundError(PollError):
    """Raised when a manager cannot access the selected building."""


class PollNotFoundError(PollError):
    """Raised when a user cannot access a poll."""


class PollClosedError(PollError):
    """Raised when a closed poll cannot accept a vote."""


class DuplicateVoteError(PollError):
    """Raised when a resident has already voted in a poll."""


class InvalidPollOptionSelectionError(PollError):
    """Raised when the selected option does not belong to the poll."""


class InvalidTextResponseError(PollError):
    """Raised when text is submitted for a poll without a text box."""


class InvalidPollTransitionError(PollError):
    """Raised when a poll cannot move to the requested status."""
