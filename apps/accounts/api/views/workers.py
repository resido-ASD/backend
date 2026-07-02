from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.serializers.user import UserSummarySerializer
from apps.accounts.services.users import list_service_workers


class WorkerListAPIView(APIView):
    permission_classes = (IsAuthenticated,)

    @extend_schema(
        operation_id="auth_workers_list",
        summary="List service workers",
        description=(
            "Returns active users with the service worker role."
        ),
        tags=["Authentication"],
        responses={
            status.HTTP_200_OK: UserSummarySerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials were not provided.",
            ),
        },
    )
    def get(self, request: Request) -> Response:
        workers = list_service_workers()
        output_serializer = UserSummarySerializer(workers, many=True)

        return Response(
            data=output_serializer.data,
            status=status.HTTP_200_OK,
        )
