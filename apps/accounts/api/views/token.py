from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.serializers.token import (
    AccessTokenResponseSerializer,
    RefreshTokenSerializer,
)
from apps.accounts.exceptions import (
    InactiveAccountError,
    InvalidRefreshTokenError,
)
from apps.accounts.services.authentication import (
    refresh_access_token,
    revoke_refresh_token,
)


class RefreshTokenAPIView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    @extend_schema(
        operation_id="auth_token_refresh",
        summary="Refresh access token",
        description=(
            "Creates a new access token using a valid refresh token."
        ),
        tags=["Authentication"],
        auth=[],
        request=RefreshTokenSerializer,
        responses={
            status.HTTP_200_OK: AccessTokenResponseSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description="Request data is invalid.",
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description=(
                    "The refresh token is invalid, expired, or revoked."
                ),
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="The user account is inactive.",
            ),
        },
    )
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
                    "detail": (
                        "Invalid, expired, or revoked refresh token."
                    ),
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )
        except InactiveAccountError:
            return Response(
                data={"detail": "This account is inactive."},
                status=status.HTTP_403_FORBIDDEN,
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


class LogoutAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        operation_id="auth_logout",
        summary="Logout user",
        description=(
            "Logs out the authenticated user by blacklisting "
            "the supplied refresh token."
        ),
        tags=["Authentication"],
        request=RefreshTokenSerializer,
        responses={
            status.HTTP_204_NO_CONTENT: OpenApiResponse(
                description="The user was logged out successfully.",
            ),
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description=(
                    "The refresh token is invalid, expired, revoked, "
                    "or does not belong to the authenticated user."
                ),
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description=(
                    "Authentication credentials were not provided, are "
                    "invalid, or belong to an inactive account."
                ),
            ),
        },
    )
    def post(self, request: Request) -> Response:
        input_serializer = RefreshTokenSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        try:
            revoke_refresh_token(
                refresh_token=input_serializer.validated_data["refresh"],
                user=request.user,
            )
        except InvalidRefreshTokenError:
            return Response(
                data={
                    "detail": (
                        "Invalid, expired, revoked, or unauthorized "
                        "refresh token."
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            status=status.HTTP_204_NO_CONTENT,
        )
