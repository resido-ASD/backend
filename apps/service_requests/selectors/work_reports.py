from apps.service_requests.exceptions import (
    ServiceRequestAccessDeniedError,
    ServiceRequestNotFoundError,
    WorkReportNotFoundError,
)
from apps.service_requests.models import ServiceRequest, WorkReport


def list_manager_work_reports(*, manager, ordering="-submitted_at"):
    allowed_ordering = {
        "submitted_at": "submitted_at",
        "-submitted_at": "-submitted_at",
        "amount": "amount",
        "-amount": "-amount",
    }
    return WorkReport.objects.filter(
        service_request__building__manager=manager,
    ).select_related(
        "service_request",
        "service_request__building",
        "worker",
    ).order_by(allowed_ordering.get(ordering, "-submitted_at"), "-id")


def get_work_report_for_request(*, service_request_id: int, user):
    service_request = (
        ServiceRequest.objects.select_related("building")
        .filter(pk=service_request_id)
        .first()
    )
    if service_request is None:
        raise ServiceRequestNotFoundError()

    if user.role == "manager":
        if service_request.building.manager_id != user.pk:
            raise ServiceRequestAccessDeniedError()
    elif user.role == "service_worker":
        if service_request.assigned_worker_id != user.pk:
            raise ServiceRequestAccessDeniedError()
    else:
        raise ServiceRequestAccessDeniedError()

    work_report = (
        WorkReport.objects.select_related("worker", "service_request")
        .filter(service_request=service_request)
        .first()
    )
    if work_report is None:
        raise WorkReportNotFoundError()
    return work_report
