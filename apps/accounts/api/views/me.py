from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.serializers.user import CurrentUserSerializer
from apps.accounts.services.users import get_current_user


class CurrentUserAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        operation_id="auth_me",
        summary="Get current user",
        description=(
            "Returns the authenticated profile. Residents receive their "
            "active unit, building, and building manager. Managers receive "
            "their managed buildings."
        ),
        tags=["Authentication"],
        responses={
            status.HTTP_200_OK: CurrentUserSerializer,
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description=(
                    "Authentication credentials were not provided, are "
                    "invalid, or belong to an inactive account."
                ),
            ),
        },
    )
    def get(self, request: Request) -> Response:
        user = get_current_user(user=request.user)
        output_serializer = CurrentUserSerializer(instance=user)

        return Response(
            data=output_serializer.data,
            status=status.HTTP_200_OK,
        )
