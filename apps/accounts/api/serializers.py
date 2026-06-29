from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import (
    ImproperlyConfigured,
    ValidationError as DjangoValidationError,
)
from rest_framework import serializers


class RegisterSerializer(serializers.Serializer):
    first_name = serializers.CharField(
        max_length=150,
        allow_blank=False,
        trim_whitespace=True,
    )
    last_name = serializers.CharField(
        max_length=150,
        allow_blank=False,
        trim_whitespace=True,
    )
    email = serializers.EmailField(
        max_length=254,
        allow_blank=False,
    )
    username = serializers.CharField(
        max_length=150,
        allow_blank=False,
        trim_whitespace=True,
    )
    role = serializers.CharField(
        max_length=30,
        allow_blank=False,
        trim_whitespace=True,
    )
    password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        style={"input_type": "password"},
    )
    password_confirm = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
        style={"input_type": "password"},
    )

    def validate_email(self, value: str) -> str:
        normalized_email = BaseUserManager.normalize_email(value).lower()

        self._ensure_unique(
            field_name="email",
            value=normalized_email,
            error_message="A user with this email already exists.",
        )

        return normalized_email

    def validate_username(self, value: str) -> str:
        User = get_user_model()
        normalized_username = User.normalize_username(value.strip())

        self._ensure_unique(
            field_name="username",
            value=normalized_username,
            error_message="A user with this username already exists.",
        )

        return normalized_username

    def validate_role(self, value: str) -> str:
        User = get_user_model()

        allowed_roles = {
            User.Role.RESIDENT,
            User.Role.MANAGER,
            User.Role.SERVICE_WORKER,
        }

        if value not in allowed_roles:
            raise serializers.ValidationError(
                "The selected role is not allowed for public registration."
            )

        return value

    def validate(self, attrs: dict) -> dict:
        self._validate_password_confirmation(attrs)
        self._validate_password_strength(attrs)

        return attrs

    @staticmethod
    def _validate_password_confirmation(attrs: dict) -> None:
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {
                    "password_confirm": (
                        "Password confirmation does not match."
                    )
                }
            )

    @staticmethod
    def _validate_password_strength(attrs: dict) -> None:
        User = get_user_model()

        candidate_user = User(
            first_name=attrs["first_name"],
            last_name=attrs["last_name"],
            email=attrs["email"],
            username=attrs["username"],
            role=attrs["role"],
        )

        try:
            validate_password(
                password=attrs["password"],
                user=candidate_user,
            )
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                {"password": list(exc.messages)}
            ) from exc

    @staticmethod
    def _ensure_unique(
        *,
        field_name: str,
        value: str,
        error_message: str,
    ) -> None:
        User = get_user_model()
        lookup = {f"{field_name}__iexact": value}

        if User.objects.filter(**lookup).exists():
            raise serializers.ValidationError(error_message)


class RegisteredUserSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    first_name = serializers.CharField(read_only=True)
    last_name = serializers.CharField(read_only=True)
    email = serializers.EmailField(read_only=True)
    username = serializers.CharField(read_only=True)
    role = serializers.CharField(read_only=True)