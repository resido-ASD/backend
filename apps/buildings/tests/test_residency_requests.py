from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.buildings.exceptions import (
    ActiveResidencyExistsError,
    DuplicateResidencyRequestError,
    ResidencyUnitUnavailableError,
)
from apps.buildings.models import (
    Building,
    ResidencyRequest,
    Unit,
    UnitResident,
)
from apps.buildings.services import create_pending_residency_request


class ResidencyRequestModelAndServiceTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="approved_manager",
            email="approved-manager@example.com",
            first_name="Approved",
            last_name="Manager",
            role=User.Role.MANAGER,
            manager_approval_status=(
                User.ManagerApprovalStatus.APPROVED
            ),
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            username="resident",
            email="resident@example.com",
            first_name="New",
            last_name="Resident",
            role=User.Role.RESIDENT,
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Selectable Building",
            address="Main Street",
            manager=self.manager,
            total_floors=4,
            total_units=8,
        )
        self.unit = Unit.objects.create(
            building=self.building,
            unit_number="101",
            floor_number=1,
        )

    def test_service_creates_pending_request(self):
        residency_request = create_pending_residency_request(
            resident=self.resident,
            unit_id=self.unit.pk,
        )

        self.assertEqual(
            residency_request.status,
            ResidencyRequest.Status.PENDING,
        )
        self.assertEqual(residency_request.resident, self.resident)
        self.assertEqual(residency_request.unit, self.unit)
        self.assertIsNone(residency_request.reviewed_by)
        self.assertIsNone(residency_request.reviewed_at)

    def test_only_one_pending_request_is_allowed_per_resident(self):
        create_pending_residency_request(
            resident=self.resident,
            unit_id=self.unit.pk,
        )
        second_unit = Unit.objects.create(
            building=self.building,
            unit_number="102",
            floor_number=1,
        )

        with self.assertRaises(DuplicateResidencyRequestError):
            create_pending_residency_request(
                resident=self.resident,
                unit_id=second_unit.pk,
            )

        with self.assertRaises(IntegrityError), transaction.atomic():
            ResidencyRequest.objects.create(
                resident=self.resident,
                unit=second_unit,
            )

    def test_resident_with_active_membership_cannot_request_unit(self):
        UnitResident.objects.create(
            resident=self.resident,
            unit=self.unit,
        )

        with self.assertRaises(ActiveResidencyExistsError):
            create_pending_residency_request(
                resident=self.resident,
                unit_id=self.unit.pk,
            )

    def test_moved_out_resident_can_request_again(self):
        UnitResident.objects.create(
            resident=self.resident,
            unit=self.unit,
            moved_out_at=timezone.localdate(),
        )

        residency_request = create_pending_residency_request(
            resident=self.resident,
            unit_id=self.unit.pk,
        )

        self.assertEqual(
            residency_request.status,
            ResidencyRequest.Status.PENDING,
        )

    def test_inactive_building_and_maintenance_unit_are_unavailable(self):
        self.building.status = Building.Status.INACTIVE
        self.building.save(update_fields=("status",))

        with self.assertRaises(ResidencyUnitUnavailableError):
            create_pending_residency_request(
                resident=self.resident,
                unit_id=self.unit.pk,
            )

        self.building.status = Building.Status.ACTIVE
        self.building.save(update_fields=("status",))
        self.unit.occupancy_status = Unit.OccupancyStatus.MAINTENANCE
        self.unit.save(update_fields=("occupancy_status",))

        with self.assertRaises(ResidencyUnitUnavailableError):
            create_pending_residency_request(
                resident=self.resident,
                unit_id=self.unit.pk,
            )
