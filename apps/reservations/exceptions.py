class ReservationError(Exception):
    """Base exception for reservation business errors."""


class AmenityNotFoundError(ReservationError):
    """Raised when the selected amenity does not exist."""


class AmenityUnavailableError(ReservationError):
    """Raised when the selected amenity is inactive."""


class ReservationAccessDeniedError(ReservationError):
    """Raised when a resident cannot use the selected amenity."""


class InvalidReservationTimeError(ReservationError):
    """Raised when a reservation time range is invalid."""


class ReservationCapacityExceededError(ReservationError):
    """Raised when an amenity has no capacity for a time range."""


class ConflictingReservationError(ReservationError):
    """Raised when a resident already has an overlapping reservation."""


class ReservationNotFoundError(ReservationError):
    """Raised when a resident cannot access a reservation."""

