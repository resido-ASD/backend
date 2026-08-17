from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.buildings.models import (
    Building,
    ResidencyRequest,
    Unit,
    UnitResident,
)


class ManagerResidencyRequestAPITests(APITestCase):
    password = "S3cure!Pass2026"

    def setUp(self):
        self.User = get_user_model()
        self.client = APIClient()
        self.manager = self.create_manager("manager")
        self.other_manager = self.create_manager("other_manager")
        self.pending_manager = self.create_manager(
            "pending_manager",
            approval_status=self.User.ManagerApprovalStatus.PENDING,
        )
        self.rejected_manager = self.create_manager(
            "rejected_manager",
            approval_status=self.User.ManagerApprovalStatus.REJECTED,
        )
        self.resident = self.create_resident("resident")
        self.other_resident = self.create_resident("other_resident")
        self.building = self.create_building(
            manager=self.manager,
            name="Managed Building",
        )
        self.other_building = self.create_building(
            manager=self.other_manager,
            name="Other Building",
        )
        self.unit = self.create_unit(self.building, "101")
        self.other_unit = self.create_unit(self.other_building, "201")
        self.residency_request = ResidencyRequest.objects.create(
            resident=self.resident,
            unit=self.unit,
        )
        self.other_request = ResidencyRequest.objects.create(
            resident=self.other_resident,
            unit=self.other_unit,
        )

    def create_manager(self, username, approval_status=None):
        if approval_status is None:
            approval_status = self.User.ManagerApprovalStatus.APPROVED

        return self.User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            first_name="Building",
            last_name="Manager",
            role=self.User.Role.MANAGER,
            manager_approval_status=approval_status,
            password=self.password,
        )

    def create_resident(self, username):
        return self.User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            first_name="Unit",
            last_name="Resident",
            role=self.User.Role.RESIDENT,
            password=self.password,
        )

    @staticmethod
    def create_building(*, manager, name):
        return Building.objects.create(
            name=name,
            address="Main Street",
            manager=manager,
            total_floors=4,
            total_units=8,
        )

    @staticmethod
    def create_unit(building, unit_number):
        return Unit.objects.create(
            building=building,
            unit_number=unit_number,
            floor_number=1,
        )

    def authenticate(self, user=None):
        self.client.force_authenticate(user=user or self.manager)

    def review_url(self, action, residency_request=None):
        residency_request = residency_request or self.residency_request
        return reverse(
            f"buildings:{action}-residency-request",
            kwargs={"residency_request_id": residency_request.pk},
        )

    def test_list_only_returns_requests_for_managed_buildings(self):
        self.authenticate()

        with self.assertNumQueries(1):
            response = self.client.get(
                reverse("buildings:manager-residency-request-list")
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data],
            [self.residency_request.pk],
        )
        self.assertEqual(response.data[0]["unit_number"], "101")
        self.assertEqual(response.data[0]["resident_username"], "resident")

    def test_only_approved_manager_can_list_requests(self):
        for user in (
            self.pending_manager,
            self.rejected_manager,
            self.resident,
        ):
            self.authenticate(user)
            response = self.client.get(
                reverse("buildings:manager-residency-request-list")
            )
            self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_approve_creates_membership_and_updates_all_states(self):
        self.authenticate()

        response = self.client.patch(
            self.review_url("approve"),
            {"review_note": "Identity verified."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.residency_request.refresh_from_db()
        self.unit.refresh_from_db()
        membership = UnitResident.objects.get(
            resident=self.resident,
            unit=self.unit,
        )
        self.assertEqual(
            self.residency_request.status,
            ResidencyRequest.Status.APPROVED,
        )
        self.assertEqual(self.residency_request.reviewed_by, self.manager)
        self.assertIsNotNone(self.residency_request.reviewed_at)
        self.assertEqual(
            self.residency_request.review_note,
            "Identity verified.",
        )
        self.assertEqual(membership.moved_in_at, timezone.localdate())
        self.assertIsNone(membership.moved_out_at)
        self.assertEqual(
            self.unit.occupancy_status,
            Unit.OccupancyStatus.OCCUPIED,
        )

    def test_reject_records_reviewer_without_creating_membership(self):
        self.authenticate()

        response = self.client.patch(
            self.review_url("reject"),
            {"review_note": "Documents do not match."},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.residency_request.refresh_from_db()
        self.unit.refresh_from_db()
        self.assertEqual(
            self.residency_request.status,
            ResidencyRequest.Status.REJECTED,
        )
        self.assertEqual(self.residency_request.reviewed_by, self.manager)
        self.assertIsNotNone(self.residency_request.reviewed_at)
        self.assertFalse(
            UnitResident.objects.filter(resident=self.resident).exists()
        )
        self.assertEqual(
            self.unit.occupancy_status,
            Unit.OccupancyStatus.VACANT,
        )

    def test_manager_cannot_review_request_from_another_building(self):
        self.authenticate()

        for action in ("approve", "reject"):
            response = self.client.patch(
                self.review_url(action, self.other_request),
                {},
                format="json",
            )
            self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

        self.other_request.refresh_from_db()
        self.assertEqual(
            self.other_request.status,
            ResidencyRequest.Status.PENDING,
        )

    def test_reviewed_request_cannot_transition_again(self):
        self.authenticate()
        first_response = self.client.patch(
            self.review_url("reject"),
            {},
            format="json",
        )
        second_response = self.client.patch(
            self.review_url("approve"),
            {},
            format="json",
        )

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            second_response.status_code,
            status.HTTP_409_CONFLICT,
        )

    def test_active_membership_prevents_approval_atomically(self):
        active_unit = self.create_unit(self.building, "102")
        UnitResident.objects.create(
            resident=self.resident,
            unit=active_unit,
            moved_in_at=timezone.localdate(),
        )
        self.authenticate()

        response = self.client.patch(
            self.review_url("approve"),
            {},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.residency_request.refresh_from_db()
        self.unit.refresh_from_db()
        self.assertEqual(
            self.residency_request.status,
            ResidencyRequest.Status.PENDING,
        )
        self.assertEqual(
            self.unit.occupancy_status,
            Unit.OccupancyStatus.VACANT,
        )
        self.assertFalse(
            UnitResident.objects.filter(
                resident=self.resident,
                unit=self.unit,
            ).exists()
        )

    def test_unavailable_unit_prevents_approval_atomically(self):
        self.unit.occupancy_status = Unit.OccupancyStatus.MAINTENANCE
        self.unit.save(update_fields=("occupancy_status",))
        self.authenticate()

        response = self.client.patch(
            self.review_url("approve"),
            {},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.residency_request.refresh_from_db()
        self.assertEqual(
            self.residency_request.status,
            ResidencyRequest.Status.PENDING,
        )
        self.assertIsNone(self.residency_request.reviewed_by)
        self.assertIsNone(self.residency_request.reviewed_at)
        self.assertFalse(
            UnitResident.objects.filter(resident=self.resident).exists()
        )

    def test_historical_membership_is_reactivated_on_approval(self):
        historical_membership = UnitResident.objects.create(
            resident=self.resident,
            unit=self.unit,
            moved_in_at=timezone.localdate(),
            moved_out_at=timezone.localdate(),
        )
        self.authenticate()

        response = self.client.patch(
            self.review_url("approve"),
            {},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        historical_membership.refresh_from_db()
        self.assertIsNone(historical_membership.moved_out_at)
        self.assertEqual(
            UnitResident.objects.filter(
                resident=self.resident,
                unit=self.unit,
            ).count(),
            1,
        )

    def test_openapi_documents_manager_residency_request_endpoints(self):
        response = self.client.get(reverse("api-schema"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        paths = response.data["paths"]
        list_path = "/api/buildings/residency-requests/"
        approve_path = (
            "/api/buildings/residency-requests/{residency_request_id}/"
            "approve/"
        )
        reject_path = (
            "/api/buildings/residency-requests/{residency_request_id}/"
            "reject/"
        )

        self.assertIn("get", paths[list_path])
        self.assertIn("patch", paths[approve_path])
        self.assertIn("409", paths[approve_path]["patch"]["responses"])
        self.assertIn("patch", paths[reject_path])
        self.assertIn("409", paths[reject_path]["patch"]["responses"])
