from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import BaseUserManager
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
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
        allow_blank=False,
        trim_whitespace=False,
        style={"input_type": "password"},
    )
    password_confirm = serializers.CharField(
        write_only=True,
        allow_blank=False,
        trim_whitespace=False,
        style={"input_type": "password"},
    )
    unit_id = serializers.IntegerField(
        write_only=True,
        required=False,
        min_value=1,
    )

    def validate_email(self, value: str) -> str:
        User = get_user_model()
        normalized_email = BaseUserManager.normalize_email(value).lower()

        if User.objects.filter(
            email__iexact=normalized_email,
        ).exists():
            raise serializers.ValidationError(
                "A user with this email already exists."
            )

        return normalized_email

    def validate_username(self, value: str) -> str:
        User = get_user_model()
        normalized_username = User.normalize_username(value.strip())

        if User.objects.filter(
            username__iexact=normalized_username,
        ).exists():
            raise serializers.ValidationError(
                "A user with this username already exists."
            )

        return normalized_username

    def validate_role(self, value: str) -> str:
        User = get_user_model()

        allowed_roles = {
            User.Role.RESIDENT.value,
            User.Role.MANAGER.value,
            User.Role.SERVICE_WORKER.value,
        }

        if value not in allowed_roles:
            raise serializers.ValidationError(
                "The selected role is not allowed for public registration."
            )

        return value

    def validate(self, attrs: dict) -> dict:
        self._validate_residency_selection(attrs)
        self._validate_password_confirmation(attrs)
        self._validate_password_strength(attrs)

        return attrs

    @staticmethod
    def _validate_residency_selection(attrs: dict) -> None:
        User = get_user_model()
        is_resident = attrs["role"] == User.Role.RESIDENT
        has_unit = "unit_id" in attrs

        if is_resident and not has_unit:
            raise serializers.ValidationError(
                {"unit_id": "Residents must select a unit."}
            )

        if not is_resident and has_unit:
            raise serializers.ValidationError(
                {"unit_id": "Only residents can select a unit."}
            )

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
