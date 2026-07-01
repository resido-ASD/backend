class ServiceRequestError(Exception):
    """Base exception for service request business errors."""


class BuildingNotFoundError(ServiceRequestError):
    """Raised when the selected building does not exist."""


class InvalidUnitError(ServiceRequestError):
    """Raised when the selected unit is invalid for the building."""