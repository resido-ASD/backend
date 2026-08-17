from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.service_requests.exceptions import (
    InvalidWorkReportStatusError,
    ServiceRequestAccessDeniedError,
    ServiceRequestNotFoundError,
    WorkReportClosedError,
    WorkReportNotDoneError,
)
from apps.service_requests.models import ServiceRequest, WorkReport


CENT = Decimal("0.01")
ALLOWED_REQUEST_STATUSES = frozenset({
    ServiceRequest.Status.ASSIGNED,
    ServiceRequest.Status.IN_PROGRESS,
    ServiceRequest.Status.COMPLETED,
})


@transaction.atomic
def save_work_report(
    *,
    service_request_id: int,
    worker,
    amount: Decimal | None = None,
    description: str | None = None,
    status: str | None = None,
):
    """Create or update the assigned worker's report for a request."""

    service_request = (
        ServiceRequest.objects.select_for_update(of=("self",))
        .select_related("building")
        .filter(pk=service_request_id)
        .first()
    )
    if service_request is None:
        raise ServiceRequestNotFoundError()
    if service_request.assigned_worker_id != worker.pk:
        raise ServiceRequestAccessDeniedError()
    if service_request.status not in ALLOWED_REQUEST_STATUSES:
        raise InvalidWorkReportStatusError()
    work_report = WorkReport.objects.select_for_update().filter(
        service_request=service_request
    ).first()
    if work_report and work_report.status == WorkReport.Status.CLOSED:
        raise WorkReportClosedError()

    if work_report is None and (amount is None or description is None):
        raise ValueError("Amount and description are required for a new work report.")
    normalized_amount = (
        Decimal(amount).quantize(CENT)
        if amount is not None else work_report.amount
    )
    if normalized_amount <= 0:
        raise ValueError("The reported amount must be greater than zero.")
    normalized_description = (
        description.strip() if description is not None else work_report.description
    )
    report_status = status or (
        work_report.status if work_report else WorkReport.Status.READY
    )

    report_values = {
        "amount": normalized_amount,
        "description": normalized_description,
        "status": report_status,
        "submitted_at": timezone.now(),
    }
    if work_report is None:
        work_report = WorkReport.objects.create(
            service_request=service_request,
            worker=worker,
            **report_values,
        )
        created = True
    else:
        for field, value in report_values.items():
            setattr(work_report, field, value)
        work_report.save(update_fields=(*report_values, "updated_at"))
        created = False

    _sync_request_status(service_request=service_request, report_status=report_status)
    return work_report, created


def _sync_request_status(*, service_request, report_status):
    """Keep the financial service-request lifecycle aligned with worker work."""
    if report_status == WorkReport.Status.DONE:
        new_status = ServiceRequest.Status.COMPLETED
        completed_at = timezone.now()
    elif report_status == WorkReport.Status.IN_PROGRESS:
        new_status = ServiceRequest.Status.IN_PROGRESS
        completed_at = None
    else:
        new_status = ServiceRequest.Status.ASSIGNED
        completed_at = None
    service_request.status = new_status
    service_request.completed_at = completed_at
    service_request.save(update_fields=("status", "completed_at", "updated_at"))


@transaction.atomic
def close_work_report(*, service_request_id: int, manager):
    service_request = (
        ServiceRequest.objects.select_for_update(of=("self",))
        .select_related("building")
        .filter(pk=service_request_id)
        .first()
    )
    if service_request is None:
        raise ServiceRequestNotFoundError()
    if service_request.building.manager_id != manager.pk:
        raise ServiceRequestAccessDeniedError()
    work_report = WorkReport.objects.select_for_update().filter(
        service_request=service_request
    ).first()
    if work_report is None:
        from apps.service_requests.exceptions import WorkReportNotFoundError
        raise WorkReportNotFoundError()
    if work_report.status == WorkReport.Status.CLOSED:
        raise WorkReportClosedError()
    if work_report.status != WorkReport.Status.DONE:
        raise WorkReportNotDoneError()
    work_report.status = WorkReport.Status.CLOSED
    work_report.closed_at = timezone.now()
    work_report.save(update_fields=("status", "closed_at", "updated_at"))
    return work_report
