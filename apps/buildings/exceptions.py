class ResidencyError(Exception):
    """Base exception for residency registration errors."""


class ResidencyUnitUnavailableError(ResidencyError):
    """Raised when the selected unit cannot receive residency requests."""


class DuplicateResidencyRequestError(ResidencyError):
    """Raised when a resident already has a pending request."""


class ActiveResidencyExistsError(ResidencyError):
    """Raised when a resident already belongs to an active unit."""


class ResidencyRequestNotFoundError(ResidencyError):
    """Raised when a manager cannot access a residency request."""


class InvalidResidencyRequestTransitionError(ResidencyError):
    """Raised when a reviewed residency request is reviewed again."""
