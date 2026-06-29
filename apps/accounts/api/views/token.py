from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.serializers.token import (
    AccessTokenResponseSerializer,
    RefreshTokenSerializer,
)
from apps.accounts.exceptions import InvalidRefreshTokenError
from apps.accounts.services.authentication import refresh_access_token


class RefreshTokenAPIView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    def post(self, request: Request) -> Response:
        input_serializer = RefreshTokenSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        try:
            access_token = refresh_access_token(
                refresh_token=input_serializer.validated_data["refresh"],
            )
        except InvalidRefreshTokenError:
            return Response(
                data={
                    "detail": "Invalid, expired, or revoked refresh token.",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        output_serializer = AccessTokenResponseSerializer(
            instance={
                "access": access_token,
            }
        )

        return Response(
            data=output_serializer.data,
            status=status.HTTP_200_OK,
        )