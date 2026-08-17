from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManager, IsManagerOrServiceWorker, IsServiceWorker
from apps.service_requests.api.serializers.work_report import (
    WorkReportInputSerializer,
    WorkReportListSerializer,
    WorkReportQuerySerializer,
    WorkReportSerializer,
)
from apps.service_requests.exceptions import (
    InvalidWorkReportStatusError,
    ServiceRequestAccessDeniedError,
    ServiceRequestNotFoundError,
    WorkReportClosedError,
    WorkReportNotDoneError,
    WorkReportNotFoundError,
)
from apps.service_requests.selectors.work_reports import (
    get_work_report_for_request,
    list_manager_work_reports,
)
from apps.service_requests.services.work_report import close_work_report, save_work_report


class WorkReportAPIView(APIView):
    def get_permissions(self):
        if self.request.method in {"POST", "PATCH"}:
            return [IsServiceWorker()]
        return [IsManagerOrServiceWorker()]

    @extend_schema(
        operation_id="service_request_work_report_detail",
        summary="Retrieve a work completion report",
        description=(
            "Managers can view reports for requests in their buildings. "
            "Service workers can view reports for their assigned requests."
        ),
        tags=["Service Requests"],
        responses={
            status.HTTP_200_OK: WorkReportSerializer,
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are missing or invalid."
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="The user cannot access this work report."
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description="The service request or work report does not exist."
            ),
        },
    )
    def get(self, request, service_request_id):
        try:
            work_report = get_work_report_for_request(
                service_request_id=service_request_id,
                user=request.user,
            )
        except ServiceRequestNotFoundError:
            return Response(
                {"detail": "Service request not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except ServiceRequestAccessDeniedError:
            return Response(
                {"detail": "You cannot access this work report."},
                status=status.HTTP_403_FORBIDDEN,
            )
        except WorkReportNotFoundError:
            return Response(
                {"detail": "Work report not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(WorkReportSerializer(work_report).data)

    @extend_schema(
        operation_id="service_request_work_report_submit",
        summary="Create or update a worker work report",
        description=(
            "Allows the assigned worker to save the amount, description, and "
            "work status. Posting again updates the existing open report."
        ),
        tags=["Service Requests"],
        request=WorkReportInputSerializer,
        responses={
            status.HTTP_201_CREATED: WorkReportSerializer,
            status.HTTP_200_OK: WorkReportSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description="Invalid amount, description, or request status."
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are missing or invalid."
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="The worker is not assigned to this request."
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description="The service request does not exist."
            ),
            status.HTTP_409_CONFLICT: OpenApiResponse(description="The work report is closed."),
        },
    )
    def post(self, request, service_request_id):
        input_serializer = WorkReportInputSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)
        try:
            work_report, created = save_work_report(
                service_request_id=service_request_id,
                worker=request.user,
                **input_serializer.validated_data,
            )
        except ServiceRequestNotFoundError:
            return Response(
                {"detail": "Service request not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except ServiceRequestAccessDeniedError:
            return Response(
                {"detail": "You are not assigned to this service request."},
                status=status.HTTP_403_FORBIDDEN,
            )
        except WorkReportClosedError:
            return Response(
                {"detail": "This work report is closed."},
                status=status.HTTP_409_CONFLICT,
            )
        except InvalidWorkReportStatusError:
            return Response(
                {
                    "detail": (
                        "Work reports can only be submitted for in-progress "
                        "or completed requests."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            WorkReportSerializer(work_report).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )

    def patch(self, request, service_request_id):
        input_serializer = WorkReportInputSerializer(data=request.data, partial=True)
        input_serializer.is_valid(raise_exception=True)
        try:
            work_report, _ = save_work_report(
                service_request_id=service_request_id,
                worker=request.user,
                **input_serializer.validated_data,
            )
        except ServiceRequestNotFoundError:
            return Response({"detail": "Service request not found."}, status=status.HTTP_404_NOT_FOUND)
        except ServiceRequestAccessDeniedError:
            return Response({"detail": "You are not assigned to this service request."}, status=status.HTTP_403_FORBIDDEN)
        except WorkReportClosedError:
            return Response({"detail": "This work report is closed."}, status=status.HTTP_409_CONFLICT)
        except InvalidWorkReportStatusError:
            return Response({"detail": "A report can only be saved for an assigned task."}, status=status.HTTP_400_BAD_REQUEST)
        except ValueError as error:
            return Response({"detail": str(error)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(WorkReportSerializer(work_report).data)


class CloseWorkReportAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="service_request_work_report_close",
        summary="Close a completed worker report",
        description="Only the manager of the request building can close a report whose worker status is done.",
        tags=["Service Requests"],
        request=None,
        responses={status.HTTP_200_OK: WorkReportSerializer},
    )
    def post(self, request, service_request_id):
        try:
            report = close_work_report(
                service_request_id=service_request_id,
                manager=request.user,
            )
        except ServiceRequestNotFoundError:
            return Response({"detail": "Service request not found."}, status=status.HTTP_404_NOT_FOUND)
        except WorkReportNotFoundError:
            return Response({"detail": "Work report not found."}, status=status.HTTP_404_NOT_FOUND)
        except ServiceRequestAccessDeniedError:
            return Response({"detail": "You cannot close this work report."}, status=status.HTTP_403_FORBIDDEN)
        except WorkReportNotDoneError:
            return Response({"detail": "Only a done work report can be closed."}, status=status.HTTP_400_BAD_REQUEST)
        except WorkReportClosedError:
            return Response({"detail": "This work report is already closed."}, status=status.HTTP_409_CONFLICT)
        return Response(WorkReportSerializer(report).data)


class ManagerWorkReportListAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="service_request_work_report_list",
        summary="List work completion reports for managed buildings",
        tags=["Service Requests"],
        parameters=[WorkReportQuerySerializer],
        responses={
            status.HTTP_200_OK: WorkReportListSerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are missing or invalid."
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only managers can access this endpoint."
            ),
        },
    )
    def get(self, request):
        query = WorkReportQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        reports = list_manager_work_reports(
            manager=request.user,
            ordering=query.validated_data.get("ordering", "-submitted_at"),
        )
        return Response(WorkReportListSerializer(reports, many=True).data)
