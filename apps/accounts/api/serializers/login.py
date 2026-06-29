from rest_framework import serializers

from apps.accounts.api.serializers.user import UserSummarySerializer


class LoginSerializer(serializers.Serializer):
    username = serializers.CharField(
        max_length=150,
        allow_blank=False,
        trim_whitespace=True,
    )
    password = serializers.CharField(
        write_only=True,
        allow_blank=False,
        trim_whitespace=False,
        style={"input_type": "password"},
    )


class LoginResponseSerializer(serializers.Serializer):
    access = serializers.CharField(read_only=True)
    refresh = serializers.CharField(read_only=True)
    user = UserSummarySerializer(read_only=True)