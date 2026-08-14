from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.service_requests.exceptions import (
    InvalidWorkReportStatusError,
    ServiceRequestAccessDeniedError,
    ServiceRequestNotFoundError,
    WorkReportAlreadySubmittedError,
)
from apps.service_requests.models import ServiceRequest, WorkReport


CENT = Decimal("0.01")
ALLOWED_STATUSES = frozenset({
    ServiceRequest.Status.IN_PROGRESS,
    ServiceRequest.Status.COMPLETED,
})


@transaction.atomic
def submit_work_report(
    *,
    service_request_id: int,
    worker,
    amount: Decimal,
    description: str,
):
    """Record the assigned worker's completion cost report for a request."""
    normalized_amount = Decimal(amount).quantize(CENT)
    if normalized_amount <= 0:
        raise ValueError("The reported amount must be greater than zero.")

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
    if WorkReport.objects.filter(service_request=service_request).exists():
        raise WorkReportAlreadySubmittedError()

    try:
        return WorkReport.objects.create(
            service_request=service_request,
            worker=worker,
            amount=normalized_amount,
            description=description.strip(),
            submitted_at=timezone.now(),
        )
    except IntegrityError as error:
        raise WorkReportAlreadySubmittedError() from error
