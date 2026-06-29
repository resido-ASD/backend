from dataclasses import dataclass

from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from rest_framework_simplejwt.tokens import RefreshToken

from apps.accounts.exceptions import (
    InactiveAccountError,
    InvalidCredentialsError,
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