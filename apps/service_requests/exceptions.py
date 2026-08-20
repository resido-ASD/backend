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


class WorkReportAlreadySubmittedError(ServiceRequestError):
    """Raised when a work report already exists for the request."""


class WorkReportNotFoundError(ServiceRequestError):
    """Raised when a work report does not exist."""


class InvalidWorkReportStatusError(ServiceRequestError):
    """Raised when the request status does not allow submitting a work report."""


class WorkReportClosedError(ServiceRequestError):
    """Raised when a closed report is edited."""


class WorkReportNotDoneError(ServiceRequestError):
    """Raised when a manager closes a report that is not done."""
