from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.buildings.models import Building, Unit, UnitResident
from apps.reservations.models import Amenity, AmenitySession, Reservation


class AmenitySessionAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="session_manager",
            email="session-manager@example.com",
            first_name="Session",
            last_name="Manager",
            role="manager",
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.other_manager = User.objects.create_user(
            username="other_session_manager",
            email="other-session-manager@example.com",
            first_name="Other",
            last_name="Manager",
            role="manager",
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            username="session_resident",
            email="session-resident@example.com",
            first_name="Session",
            last_name="Resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Session Building",
            address="Main Street",
            manager=self.manager,
            total_floors=2,
            total_units=4,
        )
        self.other_building = Building.objects.create(
            name="Other Session Building",
            address="Other Street",
            manager=self.other_manager,
            total_floors=2,
            total_units=4,
        )
        unit = Unit.objects.create(
            building=self.building,
            unit_number="101",
            floor_number=1,
        )
        UnitResident.objects.create(unit=unit, resident=self.resident)
        self.amenity = Amenity.objects.create(
            building=self.building,
            name="Gym",
            capacity=2,
        )
        self.other_amenity = Amenity.objects.create(
            building=self.other_building,
            name="Pool",
            capacity=2,
        )
        self.start_time = timezone.now() + timedelta(days=1)
        self.end_time = self.start_time + timedelta(hours=1)
        self.collection_url = reverse("reservations:session-collection")
        self.client = APIClient()

    def session_payload(self, *, amenity=None, start_time=None, end_time=None):
        return {
            "amenity_id": (amenity or self.amenity).id,
            "start_time": (start_time or self.start_time).isoformat(),
            "end_time": (end_time or self.end_time).isoformat(),
            "status": AmenitySession.Status.ACTIVE,
        }

    def test_manager_creates_and_lists_only_own_sessions(self):
        self.client.force_authenticate(self.manager)
        create_response = self.client.post(
            self.collection_url,
            self.session_payload(),
            format="json",
        )
        AmenitySession.objects.create(
            amenity=self.other_amenity,
            start_time=self.start_time,
            end_time=self.end_time,
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)

        list_response = self.client.get(self.collection_url)
        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_response.data), 1)
        self.assertEqual(list_response.data[0]["amenity_id"], self.amenity.id)

    def test_manager_cannot_manage_another_managers_session(self):
        session = AmenitySession.objects.create(
            amenity=self.other_amenity,
            start_time=self.start_time,
            end_time=self.end_time,
        )
        self.client.force_authenticate(self.manager)

        create_response = self.client.post(
            self.collection_url,
            self.session_payload(amenity=self.other_amenity),
            format="json",
        )
        update_response = self.client.patch(
            reverse("reservations:session-detail", args=[session.id]),
            {"status": AmenitySession.Status.INACTIVE},
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(update_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_resident_cannot_use_session_management_endpoints(self):
        self.client.force_authenticate(self.resident)

        list_response = self.client.get(self.collection_url)
        create_response = self.client.post(
            self.collection_url,
            self.session_payload(),
            format="json",
        )

        self.assertEqual(list_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(create_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_overlapping_active_session_is_rejected(self):
        AmenitySession.objects.create(
            amenity=self.amenity,
            start_time=self.start_time,
            end_time=self.end_time,
        )
        self.client.force_authenticate(self.manager)

        response = self.client.post(
            self.collection_url,
            self.session_payload(
                start_time=self.start_time + timedelta(minutes=30),
                end_time=self.end_time + timedelta(minutes=30),
            ),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(AmenitySession.objects.count(), 1)

    def test_resident_sees_and_reserves_active_predefined_session(self):
        session = AmenitySession.objects.create(
            amenity=self.amenity,
            start_time=self.start_time,
            end_time=self.end_time,
        )
        AmenitySession.objects.create(
            amenity=self.other_amenity,
            start_time=self.start_time,
            end_time=self.end_time,
        )
        inactive_session = AmenitySession.objects.create(
            amenity=self.amenity,
            start_time=self.start_time + timedelta(hours=2),
            end_time=self.end_time + timedelta(hours=2),
            status=AmenitySession.Status.INACTIVE,
        )
        AmenitySession.objects.create(
            amenity=self.amenity,
            start_time=timezone.now() - timedelta(hours=2),
            end_time=timezone.now() - timedelta(hours=1),
        )
        self.client.force_authenticate(self.resident)

        availability_response = self.client.get(
            reverse("reservations:availability"),
        )
        reservation_response = self.client.post(
            reverse("reservations:collection"),
            {"session_id": session.id},
            format="json",
        )
        inactive_response = self.client.post(
            reverse("reservations:collection"),
            {"session_id": inactive_session.id},
            format="json",
        )

        self.assertEqual(availability_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(availability_response.data), 1)
        self.assertEqual(availability_response.data[0]["id"], session.id)
        self.assertEqual(
            availability_response.data[0]["remaining_capacity"],
            self.amenity.capacity,
        )
        self.assertEqual(reservation_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(inactive_response.status_code, status.HTTP_400_BAD_REQUEST)
        reservation = Reservation.objects.get(pk=reservation_response.data["id"])
        self.assertEqual(reservation.session_id, session.id)
        self.assertEqual(reservation.start_time, session.start_time)
        self.assertEqual(reservation.end_time, session.end_time)

    def test_reserved_session_time_is_immutable_but_can_be_deactivated(self):
        session = AmenitySession.objects.create(
            amenity=self.amenity,
            start_time=self.start_time,
            end_time=self.end_time,
        )
        Reservation.objects.create(
            amenity=self.amenity,
            session=session,
            user=self.resident,
            start_time=session.start_time,
            end_time=session.end_time,
        )
        url = reverse("reservations:session-detail", args=[session.id])
        self.client.force_authenticate(self.manager)

        time_response = self.client.patch(
            url,
            {"end_time": (self.end_time + timedelta(hours=1)).isoformat()},
            format="json",
        )
        status_response = self.client.patch(
            url,
            {"status": AmenitySession.Status.INACTIVE},
            format="json",
        )

        self.assertEqual(time_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(status_response.status_code, status.HTTP_200_OK)
        session.refresh_from_db()
        self.assertEqual(session.status, AmenitySession.Status.INACTIVE)
