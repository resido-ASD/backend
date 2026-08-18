from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.buildings.models import Building, Unit, UnitResident
from apps.service_requests.models import ServiceRequest, WorkReport


class WorkReportAPITests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="wr-manager",
            email="wr-manager@example.com",
            first_name="Work",
            last_name="Manager",
            role="manager",
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.other_manager = User.objects.create_user(
            username="wr-other-manager",
            email="wr-other-manager@example.com",
            first_name="Other",
            last_name="Manager",
            role="manager",
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.worker = User.objects.create_user(
            username="wr-worker",
            email="wr-worker@example.com",
            first_name="Work",
            last_name="Worker",
            role="service_worker",
            password="S3cure!Pass2026",
        )
        self.other_worker = User.objects.create_user(
            username="wr-other-worker",
            email="wr-other-worker@example.com",
            first_name="Other",
            last_name="Worker",
            role="service_worker",
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            username="wr-resident",
            email="wr-resident@example.com",
            first_name="Work",
            last_name="Resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Work Report Building",
            address="Main Street",
            manager=self.manager,
            total_floors=2,
            total_units=1,
        )
        self.unit = Unit.objects.create(
            building=self.building,
            unit_number="101",
            floor_number=1,
        )
        UnitResident.objects.create(
            unit=self.unit,
            resident=self.resident,
            is_primary=True,
        )
        now = timezone.now()
        self.service_request = ServiceRequest.objects.create(
            title="Fix plumbing",
            description="Leaking pipe",
            resident=self.resident,
            building=self.building,
            unit=self.unit,
            assigned_worker=self.worker,
            assigned_by=self.manager,
            status=ServiceRequest.Status.IN_PROGRESS,
            assigned_at=now,
        )

    def submit_url(self, service_request_id=None):
        return reverse(
            "service_requests:work-report",
            kwargs={"service_request_id": service_request_id or self.service_request.id},
        )

    def list_url(self):
        return reverse("service_requests:work-report-list")

    def payload(self):
        return {
            "amount": "850000.00",
            "description": "Replaced valve and pipe fittings.",
        }

    def test_worker_can_submit_work_report(self):
        self.client.force_authenticate(user=self.worker)
        response = self.client.post(self.submit_url(), self.payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["amount"], Decimal("850000.00"))
        self.assertEqual(response.data["worker_id"], self.worker.id)
        self.assertTrue(WorkReport.objects.filter(service_request=self.service_request).exists())

    def test_repeated_submission_updates_report(self):
        self.client.force_authenticate(user=self.worker)
        first = self.client.post(self.submit_url(), self.payload(), format="json")
        second = self.client.post(self.submit_url(), self.payload(), format="json")
        self.assertEqual(first.status_code, status.HTTP_200_OK)
        self.assertEqual(second.status_code, status.HTTP_200_OK)

    def test_worker_can_update_work_report_status_and_description(self):
        self.client.force_authenticate(user=self.worker)
        created = self.client.post(
            self.submit_url(),
            {**self.payload(), "status": "ready"},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_200_OK)
        updated = self.client.post(
            self.submit_url(),
            {"status": "done", "description": "Final repair report."},
            format="json",
        )
        self.assertEqual(updated.status_code, status.HTTP_200_OK)
        self.assertEqual(updated.data["status"], "done")
        self.assertEqual(updated.data["description"], "Final repair report.")

    def test_manager_can_close_done_report(self):
        WorkReport.objects.create(
            service_request=self.service_request,
            worker=self.worker,
            amount=Decimal("850000.00"),
            description="Completed repair.",
            status="done",
            submitted_at=timezone.now(),
        )
        self.client.force_authenticate(user=self.manager)
        response = self.client.post(
            reverse(
                "service_requests:work-report-close",
                kwargs={"service_request_id": self.service_request.id},
            ),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNotNone(response.data["closed_at"])

    def test_unassigned_worker_cannot_submit(self):
        self.client.force_authenticate(user=self.other_worker)
        response = self.client.post(self.submit_url(), self.payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_assigned_request_can_receive_ready_work_report(self):
        self.service_request.status = ServiceRequest.Status.ASSIGNED
        self.service_request.save(update_fields=("status",))
        self.client.force_authenticate(user=self.worker)
        response = self.client.post(self.submit_url(), self.payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_manager_can_list_work_reports(self):
        WorkReport.objects.create(
            service_request=self.service_request,
            worker=self.worker,
            amount=Decimal("850000.00"),
            description="Completed repair.",
            submitted_at=timezone.now(),
        )
        self.client.force_authenticate(user=self.manager)
        response = self.client.get(self.list_url())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["service_request_title"], "Fix plumbing")
        self.assertEqual(response.data[0]["worker_full_name"], "Work Worker")

    def test_other_manager_cannot_see_foreign_reports(self):
        WorkReport.objects.create(
            service_request=self.service_request,
            worker=self.worker,
            amount=Decimal("850000.00"),
            description="Completed repair.",
            submitted_at=timezone.now(),
        )
        self.client.force_authenticate(user=self.other_manager)
        response = self.client.get(self.list_url())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_manager_can_get_single_work_report(self):
        WorkReport.objects.create(
            service_request=self.service_request,
            worker=self.worker,
            amount=Decimal("850000.00"),
            description="Completed repair.",
            submitted_at=timezone.now(),
        )
        self.client.force_authenticate(user=self.manager)
        response = self.client.get(self.submit_url())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["description"], "Completed repair.")

    def test_resident_cannot_submit_or_view_work_report(self):
        self.client.force_authenticate(user=self.resident)
        post_response = self.client.post(self.submit_url(), self.payload(), format="json")
        get_response = self.client.get(self.submit_url())
        self.assertEqual(post_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(get_response.status_code, status.HTTP_403_FORBIDDEN)
