from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from apps.buildings.models import Building, Unit, UnitResident
from apps.service_requests.models import ServiceRequest


class ServiceRequestModelTests(TestCase):
    def setUp(self):
        self.User = get_user_model()
        self.manager = self.User.objects.create_user(
            first_name="Building",
            last_name="Manager",
            email="manager@example.com",
            username="manager",
            role="manager",
            password="S3cure!Pass2026",
        )
        self.other_manager = self.User.objects.create_user(
            first_name="Other",
            last_name="Manager",
            email="other-manager@example.com",
            username="other_manager",
            role="manager",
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
        self.worker = self.User.objects.create_user(
            first_name="Service",
            last_name="Worker",
            email="worker@example.com",
            username="worker",
            role="service_worker",
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Sunrise Complex",
            address="Main Street",
            manager=self.manager,
            total_floors=5,
            total_units=20,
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
        )

    def test_resident_can_create_pending_request(self):
        request = ServiceRequest(
            title="Water leak",
            description="Kitchen pipe is leaking.",
            resident=self.resident,
            building=self.building,
            unit=self.unit,
        )

        request.full_clean()

        self.assertEqual(request.status, ServiceRequest.Status.PENDING)
        self.assertIsNone(request.assigned_worker)
        self.assertIsNone(request.assigned_by)

    def test_public_area_request_does_not_need_unit(self):
        request = ServiceRequest(
            title="Lobby light",
            description="Lobby light is broken.",
            resident=self.resident,
            building=self.building,
        )

        request.full_clean()

    def test_resident_role_is_required(self):
        request = ServiceRequest(
            title="Invalid",
            description="Manager cannot create resident request.",
            resident=self.manager,
            building=self.building,
        )

        with self.assertRaises(ValidationError):
            request.full_clean()

    def test_request_resident_must_belong_to_selected_unit(self):
        other_resident = self.User.objects.create_user(
            first_name="Other",
            last_name="Resident",
            email="other-resident@example.com",
            username="other_resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        request = ServiceRequest(
            title="Invalid resident",
            description="Resident does not live in this unit.",
            resident=other_resident,
            building=self.building,
            unit=self.unit,
        )

        with self.assertRaises(ValidationError):
            request.full_clean()

    def test_unit_must_belong_to_request_building(self):
        other_building = Building.objects.create(
            name="Moonlight Complex",
            address="Second Street",
            manager=self.other_manager,
            total_floors=3,
            total_units=10,
        )
        other_unit = Unit.objects.create(
            building=other_building,
            unit_number="201",
            floor_number=2,
        )
        request = ServiceRequest(
            title="Invalid unit",
            description="Unit belongs to another building.",
            resident=self.resident,
            building=self.building,
            unit=other_unit,
        )

        with self.assertRaises(ValidationError):
            request.full_clean()

    def test_building_with_requests_is_protected_from_physical_delete(self):
        ServiceRequest.objects.create(
            title="Water leak",
            description="Kitchen pipe is leaking.",
            resident=self.resident,
            building=self.building,
            unit=self.unit,
        )

        with self.assertRaises(ProtectedError):
            self.building.delete()

    def test_assigned_request_needs_worker(self):
        request = ServiceRequest(
            title="Assigned without worker",
            description="This request is invalid.",
            resident=self.resident,
            building=self.building,
            status=ServiceRequest.Status.ASSIGNED,
            assigned_by=self.manager,
            assigned_at=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            request.full_clean()

    def test_assigned_request_needs_assigning_manager(self):
        request = ServiceRequest(
            title="Assigned without manager",
            description="This request is invalid.",
            resident=self.resident,
            building=self.building,
            assigned_worker=self.worker,
            status=ServiceRequest.Status.ASSIGNED,
            assigned_at=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            request.full_clean()

    def test_assigned_request_needs_assigned_at(self):
        request = ServiceRequest(
            title="Assigned without time",
            description="This request is invalid.",
            resident=self.resident,
            building=self.building,
            assigned_worker=self.worker,
            assigned_by=self.manager,
            status=ServiceRequest.Status.ASSIGNED,
        )

        with self.assertRaises(ValidationError):
            request.full_clean()

    def test_only_building_manager_can_assign_request(self):
        request = ServiceRequest(
            title="Assign repair",
            description="Please fix the elevator.",
            resident=self.resident,
            building=self.building,
            assigned_worker=self.worker,
            assigned_by=self.other_manager,
            status=ServiceRequest.Status.ASSIGNED,
            assigned_at=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            request.full_clean()

    def test_completed_request_needs_completed_at(self):
        request = ServiceRequest(
            title="Completed without date",
            description="This request is invalid.",
            resident=self.resident,
            building=self.building,
            assigned_worker=self.worker,
            assigned_by=self.manager,
            status=ServiceRequest.Status.COMPLETED,
            assigned_at=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            request.full_clean()

    def test_completed_request_needs_assignment_details(self):
        request = ServiceRequest(
            title="Completed without assignment",
            description="This request is invalid.",
            resident=self.resident,
            building=self.building,
            status=ServiceRequest.Status.COMPLETED,
            completed_at=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            request.full_clean()

    def test_non_completed_request_cannot_have_completed_at(self):
        request = ServiceRequest(
            title="Pending with completion date",
            description="This request is invalid.",
            resident=self.resident,
            building=self.building,
            status=ServiceRequest.Status.PENDING,
            completed_at=timezone.now(),
        )

        with self.assertRaises(ValidationError):
            request.full_clean()

    def test_assigned_users_are_protected_from_physical_delete(self):
        request = ServiceRequest.objects.create(
            title="Assigned request",
            description="Please fix the elevator.",
            resident=self.resident,
            building=self.building,
            unit=self.unit,
            assigned_worker=self.worker,
            assigned_by=self.manager,
            assigned_at=timezone.now(),
            status=ServiceRequest.Status.ASSIGNED,
        )

        self.assertIsNotNone(request.pk)

        with self.assertRaises(ProtectedError):
            self.worker.delete()

        with self.assertRaises(ProtectedError):
            self.manager.delete()
