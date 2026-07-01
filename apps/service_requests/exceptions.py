class ServiceRequestError(Exception):
    """Base exception for service request business errors."""


class BuildingNotFoundError(ServiceRequestError):
    """Raised when the selected building does not exist."""


class InvalidUnitError(ServiceRequestError):
    """Raised when the selected unit is invalid for the building."""

class ServiceRequestNotFoundError(ServiceRequestError):
    """Raised when the requested service request does not exist."""


class InvalidServiceWorkerError(ServiceRequestError):
    """Raised when the selected user is not an active service worker."""


class ServiceRequestAccessDeniedError(ServiceRequestError):
    """Raised when a manager cannot manage the selected request."""

class InvalidStatusTransitionError(ServiceRequestError):
    """Raised when a requested status transition is not allowed."""