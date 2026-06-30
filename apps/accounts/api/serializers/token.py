from rest_framework import serializers


class RefreshTokenSerializer(serializers.Serializer):
    refresh = serializers.CharField(
        write_only=True,
        allow_blank=False,
        trim_whitespace=False,
    )


class AccessTokenResponseSerializer(serializers.Serializer):
    access = serializers.CharField(read_only=True)