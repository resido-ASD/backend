from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from apps.buildings.models import Building, ResidencyRequest, Unit


class ResidencyRegistrationAPITests(APITestCase):
    password = "S3cure!Pass2026"

    def setUp(self):
        User = get_user_model()
        self.client = APIClient()
        self.manager = User.objects.create_user(
            username="approved_manager",
            email="approved-manager@example.com",
            first_name="Approved",
            last_name="Manager",
            role=User.Role.MANAGER,
            manager_approval_status=(
                User.ManagerApprovalStatus.APPROVED
            ),
            password=self.password,
        )
        self.active_building = self.create_building(
            name="Active Building",
            status_value=Building.Status.ACTIVE,
        )
        self.inactive_building = self.create_building(
            name="Inactive Building",
            status_value=Building.Status.INACTIVE,
        )
        self.selectable_unit = Unit.objects.create(
            building=self.active_building,
            unit_number="101",
            floor_number=1,
            occupancy_status=Unit.OccupancyStatus.VACANT,
        )
        self.occupied_unit = Unit.objects.create(
            building=self.active_building,
            unit_number="102",
            floor_number=1,
            occupancy_status=Unit.OccupancyStatus.OCCUPIED,
        )
        self.maintenance_unit = Unit.objects.create(
            building=self.active_building,
            unit_number="103",
            floor_number=1,
            occupancy_status=Unit.OccupancyStatus.MAINTENANCE,
        )
        self.inactive_building_unit = Unit.objects.create(
            building=self.inactive_building,
            unit_number="201",
            floor_number=2,
        )

    def create_building(self, *, name, status_value):
        return Building.objects.create(
            name=name,
            address="Main Street",
            postal_code="1234567890",
            manager=self.manager,
            total_floors=4,
            total_units=8,
            status=status_value,
        )

    def registration_payload(self, **overrides):
        payload = {
            "username": "new_resident",
            "email": "new-resident@example.com",
            "first_name": "New",
            "last_name": "Resident",
            "role": "resident",
            "password": self.password,
            "password_confirm": self.password,
            "unit_id": self.selectable_unit.pk,
        }
        payload.update(overrides)
        return payload

    def test_public_options_only_return_selectable_units(self):
        with self.assertNumQueries(2):
            response = self.client.get(
                reverse("buildings:registration-options")
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["id"], self.active_building.pk)
        unit_ids = {unit["id"] for unit in response.data[0]["units"]}
        self.assertEqual(
            unit_ids,
            {self.selectable_unit.pk, self.occupied_unit.pk},
        )
        self.assertNotIn("manager", response.data[0])
        self.assertNotIn("residents", response.data[0]["units"][0])

    def test_resident_registration_creates_pending_request(self):
        response = self.client.post(
            reverse("accounts:register"),
            self.registration_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        resident = get_user_model().objects.get(username="new_resident")
        residency_request = ResidencyRequest.objects.get(resident=resident)
        self.assertEqual(residency_request.unit, self.selectable_unit)
        self.assertEqual(
            residency_request.status,
            ResidencyRequest.Status.PENDING,
        )

    def test_resident_must_select_unit(self):
        payload = self.registration_payload()
        payload.pop("unit_id")

        response = self.client.post(
            reverse("accounts:register"),
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("unit_id", response.data)

    def test_non_resident_cannot_select_unit(self):
        response = self.client.post(
            reverse("accounts:register"),
            self.registration_payload(role="service_worker"),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("unit_id", response.data)

    def test_unavailable_unit_rolls_back_user_creation(self):
        for unit in (self.maintenance_unit, self.inactive_building_unit):
            payload = self.registration_payload(unit_id=unit.pk)
            response = self.client.post(
                reverse("accounts:register"),
                payload,
                format="json",
            )

            self.assertEqual(
                response.status_code,
                status.HTTP_400_BAD_REQUEST,
            )
            self.assertFalse(
                get_user_model().objects.filter(
                    username=payload["username"],
                ).exists()
            )

    def test_openapi_documents_residency_registration_endpoints(self):
        response = self.client.get(reverse("api-schema"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        schema = response.data
        registration_operation = schema["paths"]["/api/auth/register/"][
            "post"
        ]
        options_operation = schema["paths"][
            "/api/buildings/registration-options/"
        ]["get"]

        register_properties = schema["components"]["schemas"]["Register"][
            "properties"
        ]
        self.assertIn("unit_id", register_properties)
        self.assertIn("409", registration_operation["responses"])
        self.assertIn("200", options_operation["responses"])
