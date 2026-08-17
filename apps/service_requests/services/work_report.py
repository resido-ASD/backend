from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.service_requests.exceptions import (
    InvalidWorkReportStatusError,
    ServiceRequestAccessDeniedError,
    ServiceRequestNotFoundError,
    WorkReportAlreadySubmittedError,
    WorkReportClosedError,
    WorkReportNotDoneError,
)
from apps.service_requests.models import ServiceRequest, WorkReport


CENT = Decimal("0.01")
ALLOWED_STATUSES = frozenset({
    ServiceRequest.Status.ASSIGNED,
    ServiceRequest.Status.IN_PROGRESS,
    ServiceRequest.Status.COMPLETED,
})


@transaction.atomic
def submit_work_report(
    *,
    service_request_id: int,
    worker,
    amount: Decimal | None = None,
    description: str | None = None,
    status: str | None = None,
):
    """Record the assigned worker's completion cost report for a request."""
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
    if service_request.status not in ALLOWED_STATUSES:
        raise InvalidWorkReportStatusError()
    report = WorkReport.objects.select_for_update().filter(service_request=service_request).first()
    if report is not None:
        if report.closed_at:
            raise WorkReportClosedError()
        if amount is not None:
            report.amount = Decimal(amount).quantize(CENT)
        if description is not None:
            report.description = description.strip()
        if status is not None:
            report.status = status
        report.save()
        return report

    if amount is None or description is None:
        raise ValueError("Amount and description are required for a new work report.")
    normalized_amount = Decimal(amount).quantize(CENT)
    if normalized_amount <= 0:
        raise ValueError("The reported amount must be greater than zero.")

    try:
        return WorkReport.objects.create(
            service_request=service_request,
            worker=worker,
            amount=normalized_amount,
            description=description.strip(),
            status=status or WorkReport.Status.READY,
            submitted_at=timezone.now(),
        )
    except IntegrityError as error:
        raise WorkReportAlreadySubmittedError() from error


@transaction.atomic
def close_work_report(*, service_request_id: int, manager):
    report = (
        WorkReport.objects.select_for_update()
        .select_related("service_request__building")
        .filter(service_request_id=service_request_id)
        .first()
    )
    if report is None:
        raise WorkReportAlreadySubmittedError()
    if report.service_request.building.manager_id != manager.pk:
        raise ServiceRequestAccessDeniedError()
    if report.status != WorkReport.Status.DONE:
        raise WorkReportNotDoneError()
    if report.closed_at:
        return report
    report.closed_at = timezone.now()
    report.closed_by = manager
    report.save(update_fields=("closed_at", "closed_by", "updated_at"))
    return report
