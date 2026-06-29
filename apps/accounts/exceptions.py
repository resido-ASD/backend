class InvalidCredentialsError(Exception):
    """Raised when the supplied login credentials are invalid."""


class InactiveAccountError(Exception):
    """Raised when an inactive user attempts to log in."""