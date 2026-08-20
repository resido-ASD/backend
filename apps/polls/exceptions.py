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
    """Raised when a manager cannot access a poll."""