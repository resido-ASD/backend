class AnnouncementError(Exception):
    """Base exception for announcement business errors."""


class BuildingNotFoundError(AnnouncementError):
    """Raised when the selected building does not exist."""


class AnnouncementNotFoundError(AnnouncementError):
    """Raised when a manager cannot access an announcement."""


class AnnouncementAccessDeniedError(AnnouncementError):
    """Raised when a manager does not manage the selected building."""


class InvalidAnnouncementTransitionError(AnnouncementError):
    """Raised when an announcement cannot move to the requested status."""
