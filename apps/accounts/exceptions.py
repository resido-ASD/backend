class AccountError(Exception):
    """Base exception for account-related business errors."""


class InvalidCredentialsError(AccountError):
    """Raised when the supplied login credentials are invalid."""


class InactiveAccountError(AccountError):
    """Raised when an inactive user attempts to log in."""


class InvalidRefreshTokenError(AccountError):
    """Raised when a refresh token is invalid, expired, or revoked."""