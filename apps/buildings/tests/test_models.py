from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.buildings.models import Building, Unit, UnitResident


class BuildingModelTests(TestCase):
    def setUp(self):
        self.User = get_user_model()
        self.manager = self.User.objects.create_user(
            first_name="Building",
            last_name="Manager",
            email="manager@example.com",
            username="manager",
            role="manager",
            manager_approval_status=(
                self.User.ManagerApprovalStatus.APPROVED
            ),
            password="S3cure!Pass2026",
        )
        self.resident = self.User.objects.create_user(
            first_name="Unit",
            last_name="Resident",
            email="resident@example.com",
            username="resident",
            role="resident",
            password="S3cure!Pass2026",
        )

    def test_building_requires_manager_role(self):
        building = Building(
            name="Sunrise Complex",
            address="Main Street",
            manager=self.resident,
            total_floors=5,
            total_units=20,
        )

        with self.assertRaises(ValidationError):
            building.full_clean()

    def test_building_requires_approved_manager(self):
        pending_manager = self.User.objects.create_user(
            first_name="Pending",
            last_name="Manager",
            email="pending-manager@example.com",
            username="pending_manager",
            role=self.User.Role.MANAGER,
            password="S3cure!Pass2026",
        )
        building = Building(
            name="Pending Complex",
            address="Main Street",
            manager=pending_manager,
            total_floors=5,
            total_units=20,
        )

        with self.assertRaises(ValidationError):
            building.full_clean()

    def test_building_requires_positive_counts(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Building.objects.create(
                name="Invalid Complex",
                address="Main Street",
                manager=self.manager,
                total_floors=0,
                total_units=0,
            )

    def test_unit_number_is_unique_per_building(self):
        building = Building.objects.create(
            name="Sunrise Complex",
            address="Main Street",
            manager=self.manager,
            total_floors=5,
            total_units=20,
        )
        Unit.objects.create(
            building=building,
            unit_number="101",
            floor_number=1,
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            Unit.objects.create(
                building=building,
                unit_number="101",
                floor_number=1,
            )

    def test_unit_requires_resident_role(self):
        building = Building.objects.create(
            name="Sunrise Complex",
            address="Main Street",
            manager=self.manager,
            total_floors=5,
            total_units=20,
        )
        unit = Unit.objects.create(
            building=building,
            unit_number="101",
            floor_number=1,
        )
        unit_resident = UnitResident(
            unit=unit,
            resident=self.manager,
        )

        with self.assertRaises(ValidationError):
            unit_resident.full_clean()

    def test_unit_floor_cannot_be_negative(self):
        building = Building.objects.create(
            name="Sunrise Complex",
            address="Main Street",
            manager=self.manager,
            total_floors=5,
            total_units=20,
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            Unit.objects.create(
                building=building,
                unit_number="B1",
                floor_number=-1,
            )

    def test_vacant_unit_cannot_have_residents(self):
        building = Building.objects.create(
            name="Sunrise Complex",
            address="Main Street",
            manager=self.manager,
            total_floors=5,
            total_units=20,
        )
        unit = Unit.objects.create(
            building=building,
            unit_number="101",
            floor_number=1,
            occupancy_status=Unit.OccupancyStatus.VACANT,
        )
        UnitResident.objects.create(
            unit=unit,
            resident=self.resident,
        )

        with self.assertRaises(ValidationError):
            unit.full_clean()

    def test_vacant_unit_can_keep_residency_history(self):
        building = Building.objects.create(
            name="History Complex",
            address="Main Street",
            manager=self.manager,
            total_floors=5,
            total_units=20,
        )
        unit = Unit.objects.create(
            building=building,
            unit_number="101",
            floor_number=1,
            occupancy_status=Unit.OccupancyStatus.VACANT,
        )
        UnitResident.objects.create(
            unit=unit,
            resident=self.resident,
            moved_out_at=timezone.localdate(),
        )

        unit.full_clean()

    def test_occupied_unit_must_have_residents(self):
        building = Building.objects.create(
            name="Sunrise Complex",
            address="Main Street",
            manager=self.manager,
            total_floors=5,
            total_units=20,
        )
        unit = Unit.objects.create(
            building=building,
            unit_number="101",
            floor_number=1,
            occupancy_status=Unit.OccupancyStatus.OCCUPIED,
        )

        with self.assertRaises(ValidationError):
            unit.full_clean()

    def test_unit_can_have_multiple_residents(self):
        second_resident = self.User.objects.create_user(
            first_name="Second",
            last_name="Resident",
            email="second-resident@example.com",
            username="second_resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        building = Building.objects.create(
            name="Sunrise Complex",
            address="Main Street",
            manager=self.manager,
            total_floors=5,
            total_units=20,
        )
        unit = Unit.objects.create(
            building=building,
            unit_number="101",
            floor_number=1,
            occupancy_status=Unit.OccupancyStatus.OCCUPIED,
        )

        UnitResident.objects.create(
            unit=unit,
            resident=self.resident,
            is_primary=True,
        )
        UnitResident.objects.create(
            unit=unit,
            resident=second_resident,
        )

        self.assertEqual(unit.residents.count(), 2)
