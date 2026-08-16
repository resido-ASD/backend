from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManagerOrServiceWorker
from apps.service_requests.api.serializers.service_request import (
    WorkerTaskSerializer,
)
from apps.service_requests.services.worker_tasks import list_worker_tasks


class WorkerTaskListAPIView(APIView):
    permission_classes = (IsManagerOrServiceWorker,)

    @extend_schema(
        operation_id="service_requests_worker_tasks_list",
        summary="List worker tasks",
        description=(
            "Returns service requests assigned to the specified worker. "
            "Managers can view any worker's tasks; service workers can "
            "only view their own."
        ),
        tags=["Service Requests"],
        responses={
            status.HTTP_200_OK: WorkerTaskSerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials were not provided.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="The user cannot view these worker tasks.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description="The worker was not found.",
            ),
        },
    )
    def get(self, request: Request, worker_id: int) -> Response:
        tasks = list_worker_tasks(
            worker_id=worker_id,
            request_user=request.user,
        )
        output_serializer = WorkerTaskSerializer(tasks, many=True)

        return Response(
            data=output_serializer.data,
            status=status.HTTP_200_OK,
        )
