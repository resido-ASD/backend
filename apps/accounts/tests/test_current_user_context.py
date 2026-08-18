from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.buildings.models import Building, Unit, UnitResident


class CurrentUserContextAPITests(APITestCase):
    password = "S3cure!Pass2026"

    def setUp(self):
        self.User = get_user_model()
        self.client = APIClient()
        self.manager = self.User.objects.create_user(
            username="building_manager",
            email="building-manager@example.com",
            first_name="Building",
            last_name="Manager",
            role=self.User.Role.MANAGER,
            manager_approval_status=(
                self.User.ManagerApprovalStatus.APPROVED
            ),
            password=self.password,
        )
        self.resident = self.User.objects.create_user(
            username="resident",
            email="resident@example.com",
            first_name="Unit",
            last_name="Resident",
            role=self.User.Role.RESIDENT,
            password=self.password,
        )
        self.building = Building.objects.create(
            name="Current Building",
            address="Main Street",
            manager=self.manager,
            total_floors=4,
            total_units=8,
        )
        self.unit = Unit.objects.create(
            building=self.building,
            unit_number="101",
            floor_number=1,
            occupancy_status=Unit.OccupancyStatus.OCCUPIED,
        )
        UnitResident.objects.create(
            unit=self.unit,
            resident=self.resident,
            is_primary=True,
            moved_in_at=timezone.localdate(),
        )

    def get_profile(self, user):
        self.client.force_authenticate(user=user)
        return self.client.get(reverse("accounts:me"))

    def test_resident_receives_active_unit_building_and_manager(self):
        with self.assertNumQueries(1):
            response = self.get_profile(self.resident)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        residency = response.data["active_residency"]
        self.assertEqual(
            residency["building"],
            {"id": self.building.pk, "name": "Current Building"},
        )
        self.assertEqual(
            residency["unit"],
            {"id": self.unit.pk, "unit_number": "101"},
        )
        self.assertEqual(residency["manager"]["id"], self.manager.pk)
        self.assertEqual(
            residency["manager"]["username"],
            self.manager.username,
        )
        self.assertEqual(response.data["managed_buildings"], [])

    def test_ended_residency_is_not_returned(self):
        membership = UnitResident.objects.get(resident=self.resident)
        membership.moved_out_at = timezone.localdate()
        membership.save(update_fields=("moved_out_at",))

        response = self.get_profile(self.resident)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data["active_residency"])

    def test_manager_receives_only_managed_buildings(self):
        other_manager = self.User.objects.create_user(
            username="other_manager",
            email="other-manager@example.com",
            first_name="Other",
            last_name="Manager",
            role=self.User.Role.MANAGER,
            manager_approval_status=(
                self.User.ManagerApprovalStatus.APPROVED
            ),
            password=self.password,
        )
        Building.objects.create(
            name="Other Building",
            address="Side Street",
            manager=other_manager,
            total_floors=2,
            total_units=4,
        )

        with self.assertNumQueries(1):
            response = self.get_profile(self.manager)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data["active_residency"])
        self.assertEqual(
            response.data["managed_buildings"],
            [
                {
                    "id": self.building.pk,
                    "name": "Current Building",
                    "status": Building.Status.ACTIVE,
                }
            ],
        )

    def test_service_worker_receives_no_building_context(self):
        worker = self.User.objects.create_user(
            username="worker",
            email="worker@example.com",
            first_name="Service",
            last_name="Worker",
            role=self.User.Role.SERVICE_WORKER,
            password=self.password,
        )

        with self.assertNumQueries(0):
            response = self.get_profile(worker)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIsNone(response.data["active_residency"])
        self.assertEqual(response.data["managed_buildings"], [])

    def test_openapi_documents_current_user_building_context(self):
        response = self.client.get(reverse("api-schema"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        profile_schema = response.data["components"]["schemas"][
            "CurrentUser"
        ]["properties"]
        self.assertIn("active_residency", profile_schema)
        self.assertIn("managed_buildings", profile_schema)
