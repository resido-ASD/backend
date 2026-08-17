from django.urls import path

from apps.service_requests.api.views.assignment import (
    AssignServiceRequestAPIView,
)
from apps.service_requests.api.views.collection import (
    ServiceRequestCollectionAPIView,
)
from apps.service_requests.api.views.status_update import (
    UpdateServiceRequestStatusAPIView,
)
from apps.service_requests.api.views.worker_tasks import (
    WorkerTaskListAPIView,
)
from apps.service_requests.api.views.work_report import (
    CloseWorkReportAPIView,
    ManagerWorkReportListAPIView,
    WorkReportAPIView,
)

app_name = "service_requests"

urlpatterns = [
    path(
        "work-reports/",
        ManagerWorkReportListAPIView.as_view(),
        name="work-report-list",
    ),
    path(
        "",
        ServiceRequestCollectionAPIView.as_view(),
        name="collection",
    ),
    path(
        "<int:service_request_id>/assign/",
        AssignServiceRequestAPIView.as_view(),
        name="assign",
    ),
    path(
        "<int:service_request_id>/status/",
        UpdateServiceRequestStatusAPIView.as_view(),
        name="status-update",
    ),
    path(
        "<int:service_request_id>/work-report/",
        WorkReportAPIView.as_view(),
        name="work-report",
    ),
    path(
        "<int:service_request_id>/work-report/close/",
        CloseWorkReportAPIView.as_view(),
        name="work-report-close",
    ),
    path(
        "workers/<int:worker_id>/tasks/",
        WorkerTaskListAPIView.as_view(),
        name="worker-tasks",
    ),
]
