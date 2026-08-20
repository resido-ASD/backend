from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.buildings.models import Building, Unit, UnitResident


class ContactListAPITests(APITestCase):
    password = "S3cure!Pass2026"

    def setUp(self):
        self.User = get_user_model()
        self.manager = self.create_manager("manager")
        self.other_manager = self.create_manager("other_manager")
        self.pending_manager = self.create_manager(
            "pending_manager",
            approval_status=self.User.ManagerApprovalStatus.PENDING,
        )
        self.resident = self.create_resident("resident")
        self.neighbor = self.create_resident("neighbor")
        self.outside_resident = self.create_resident("outside_resident")
        self.inactive_resident = self.create_resident(
            "inactive_resident",
            is_active=False,
        )
        self.worker = self.create_worker("worker")
        self.inactive_worker = self.create_worker(
            "inactive_worker",
            is_active=False,
        )

        self.building = self.create_building(
            manager=self.manager,
            name="Managed Building",
        )
        self.other_building = self.create_building(
            manager=self.other_manager,
            name="Other Building",
        )
        self.resident_unit = self.create_unit(self.building, "101")
        self.neighbor_unit = self.create_unit(self.building, "102")
        self.inactive_resident_unit = self.create_unit(self.building, "103")
        self.outside_unit = self.create_unit(self.other_building, "201")

        self.add_residency(self.resident, self.resident_unit)
        self.add_residency(self.neighbor, self.neighbor_unit)
        self.add_residency(self.outside_resident, self.outside_unit)
        self.add_residency(
            self.inactive_resident,
            self.inactive_resident_unit,
        )

        self.url = reverse("messenger:contact-list")

    def create_manager(self, username, approval_status=None):
        approval_status = approval_status or (
            self.User.ManagerApprovalStatus.APPROVED
        )
        return self.User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            first_name="Building",
            last_name="Manager",
            role=self.User.Role.MANAGER,
            manager_approval_status=approval_status,
            password=self.password,
        )

    def create_resident(self, username, is_active=True):
        return self.User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            first_name="Unit",
            last_name="Resident",
            role=self.User.Role.RESIDENT,
            password=self.password,
            is_active=is_active,
        )

    def create_worker(self, username, is_active=True):
        return self.User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            first_name="Service",
            last_name="Worker",
            role=self.User.Role.SERVICE_WORKER,
            password=self.password,
            is_active=is_active,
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
            occupancy_status=Unit.OccupancyStatus.OCCUPIED,
        )

    @staticmethod
    def add_residency(resident, unit):
        return UnitResident.objects.create(
            resident=resident,
            unit=unit,
            is_primary=True,
            moved_in_at=timezone.localdate(),
        )

    def get_usernames(self, user):
        self.client.force_authenticate(user=user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return {contact["username"] for contact in response.data}

    def test_manager_gets_active_building_members_and_all_active_workers(self):
        self.assertEqual(
            self.get_usernames(self.manager),
            {"resident", "neighbor", "worker"},
        )

    def test_resident_gets_neighbors_and_building_manager(self):
        self.assertEqual(
            self.get_usernames(self.resident),
            {"neighbor", "manager"},
        )

    def test_worker_gets_managers_of_active_buildings(self):
        self.assertEqual(
            self.get_usernames(self.worker),
            {"manager", "other_manager"},
        )

    def test_unapproved_managers_are_not_contacts(self):
        self.assertNotIn(
            "pending_manager",
            self.get_usernames(self.worker),
        )

    def test_inactive_building_members_are_not_contacts(self):
        self.building.status = Building.Status.INACTIVE
        self.building.save(update_fields=("status",))

        self.assertEqual(self.get_usernames(self.manager), {"worker"})
        self.assertEqual(self.get_usernames(self.resident), set())

    def test_unauthenticated_user_cannot_list_contacts(self):
        response = self.client.get(self.url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
