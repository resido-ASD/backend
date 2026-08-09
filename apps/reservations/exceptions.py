class ReservationError(Exception):
    """Base exception for reservation business errors."""


class AmenityNotFoundError(ReservationError):
    """Raised when the selected amenity does not exist."""


class AmenityUnavailableError(ReservationError):
    """Raised when the selected amenity is inactive."""


class AmenitySessionNotFoundError(ReservationError):
    """Raised when the selected amenity session does not exist."""


class AmenitySessionUnavailableError(ReservationError):
    """Raised when the selected amenity session cannot be reserved."""


class AmenitySessionConflictError(ReservationError):
    """Raised when an amenity already has an overlapping session."""


class AmenitySessionHasReservationsError(ReservationError):
    """Raised when reserved session times are changed."""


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


class AttendanceBeforeSessionEndError(ReservationError):
    """Raised when attendance is recorded before the session ends."""


class InvalidReservationStatusTransitionError(ReservationError):
    """Raised when a reservation cannot move to the requested status."""
