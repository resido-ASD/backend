from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.exceptions import (
    InactiveAccountError,
    InvalidCredentialsError,
    InvalidRefreshTokenError,
)


@dataclass(frozen=True, slots=True)
class LoginResult:
    user: AbstractBaseUser
    access: str
    refresh: str


def login_user(
    *,
    username: str,
    password: str,
) -> LoginResult:
    User = get_user_model()

    normalized_username = User.normalize_username(username.strip())

    user = User._default_manager.filter(
        username__iexact=normalized_username,
    ).first()

    if user is None or not user.check_password(password):
        raise InvalidCredentialsError()

    if not user.is_active:
        raise InactiveAccountError()

    refresh_token = RefreshToken.for_user(user)

    return LoginResult(
        user=user,
        access=str(refresh_token.access_token),
        refresh=str(refresh_token),
    )


def refresh_access_token(
    *,
    refresh_token: str,
) -> str:
    try:
        token = RefreshToken(refresh_token)
    except TokenError as exc:
        raise InvalidRefreshTokenError() from exc

    User = get_user_model()
    user_id = token.payload.get(api_settings.USER_ID_CLAIM)

    if user_id is None:
        raise InvalidRefreshTokenError()

    try:
        user = User._default_manager.get(
            **{api_settings.USER_ID_FIELD: user_id},
        )
    except (User.DoesNotExist, TypeError, ValueError) as exc:
        raise InvalidRefreshTokenError() from exc

    if not user.is_active:
        raise InactiveAccountError()

    return str(token.access_token)


def revoke_refresh_token(
    *,
    refresh_token: str,
    user: AbstractBaseUser,
) -> None:
    try:
        token = RefreshToken(refresh_token)
    except TokenError as exc:
        raise InvalidRefreshTokenError() from exc

    token_user_id = token.payload.get(
        api_settings.USER_ID_CLAIM,
    )

    if (
        token_user_id is None
        or str(token_user_id) != str(user.pk)
    ):
        raise InvalidRefreshTokenError()

    try:
        token.blacklist()
    except TokenError as exc:
        raise InvalidRefreshTokenError() from exc
