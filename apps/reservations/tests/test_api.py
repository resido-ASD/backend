from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.buildings.models import Building, Unit, UnitResident
from apps.reservations.models import Amenity, AmenitySession, Reservation


class ReservationAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            first_name="Building",
            last_name="Manager",
            email="api-manager@example.com",
            username="api_manager",
            role="manager",
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            first_name="First",
            last_name="Resident",
            email="api-resident@example.com",
            username="api_resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.other_resident = User.objects.create_user(
            first_name="Second",
            last_name="Resident",
            email="other-api-resident@example.com",
            username="other_api_resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="API Reservation Complex",
            address="Main Street",
            manager=self.manager,
            total_floors=2,
            total_units=4,
        )
        self.unit = Unit.objects.create(
            building=self.building,
            unit_number="101",
            floor_number=1,
        )
        UnitResident.objects.create(
            unit=self.unit,
            resident=self.resident,
        )
        UnitResident.objects.create(
            unit=self.unit,
            resident=self.other_resident,
        )
        self.amenity = Amenity.objects.create(
            building=self.building,
            name="Pool",
            capacity=1,
        )
        self.start_time = timezone.now() + timedelta(days=1)
        self.end_time = self.start_time + timedelta(hours=1)
        self.session = AmenitySession.objects.create(
            amenity=self.amenity,
            start_time=self.start_time,
            end_time=self.end_time,
        )
        self.collection_url = reverse("reservations:collection")
        self.client = APIClient()
        self.client.force_authenticate(user=self.resident)

    def reservation_payload(self):
        return {
            "session_id": self.session.id,
        }

    def test_create_list_and_cancel_reservation_flow(self):
        create_response = self.client.post(
            self.collection_url,
            self.reservation_payload(),
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            create_response.data["status"],
            Reservation.Status.CONFIRMED,
        )

        reservation_id = create_response.data["id"]
        list_response = self.client.get(self.collection_url)

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in list_response.data],
            [reservation_id],
        )

        cancel_response = self.client.patch(
            reverse("reservations:cancel", args=[reservation_id]),
        )

        self.assertEqual(cancel_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            cancel_response.data["status"],
            Reservation.Status.CANCELLED,
        )

    def test_full_session_returns_conflict(self):
        Reservation.objects.create(
            amenity=self.amenity,
            session=self.session,
            user=self.other_resident,
            start_time=self.start_time,
            end_time=self.end_time,
        )

        response = self.client.post(
            self.collection_url,
            self.reservation_payload(),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(Reservation.objects.count(), 1)

    def test_resident_sees_only_own_reservations(self):
        own_reservation = Reservation.objects.create(
            amenity=self.amenity,
            session=self.session,
            user=self.resident,
            start_time=self.start_time,
            end_time=self.end_time,
        )
        other_session = AmenitySession.objects.create(
            amenity=self.amenity,
            start_time=self.start_time + timedelta(hours=2),
            end_time=self.end_time + timedelta(hours=2),
        )
        Reservation.objects.create(
            amenity=self.amenity,
            session=other_session,
            user=self.other_resident,
            start_time=self.start_time + timedelta(hours=2),
            end_time=self.end_time + timedelta(hours=2),
        )

        response = self.client.get(self.collection_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data],
            [own_reservation.id],
        )

    def test_resident_cannot_cancel_another_residents_reservation(self):
        reservation = Reservation.objects.create(
            amenity=self.amenity,
            session=self.session,
            user=self.other_resident,
            start_time=self.start_time,
            end_time=self.end_time,
        )

        response = self.client.patch(
            reverse("reservations:cancel", args=[reservation.id]),
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.CONFIRMED)

    def test_unknown_session_returns_not_found(self):
        response = self.client.post(
            self.collection_url,
            {"session_id": self.session.id + 1000},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(Reservation.objects.count(), 0)

    def test_manager_cannot_use_resident_reservation_endpoints(self):
        self.client.force_authenticate(user=self.manager)

        list_response = self.client.get(self.collection_url)
        create_response = self.client.post(
            self.collection_url,
            self.reservation_payload(),
            format="json",
        )

        self.assertEqual(list_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(create_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_cancelled_reservation_restores_availability(self):
        reservation = Reservation.objects.create(
            amenity=self.amenity,
            session=self.session,
            user=self.resident,
            start_time=self.start_time,
            end_time=self.end_time,
        )
        availability_url = reverse("reservations:availability")
        before_cancel = self.client.get(availability_url)
        self.client.patch(
            reverse("reservations:cancel", args=[reservation.id]),
        )
        after_cancel = self.client.get(availability_url)

        self.assertEqual(before_cancel.status_code, status.HTTP_200_OK)
        self.assertEqual(
            before_cancel.data[0]["remaining_capacity"],
            0,
        )
        self.assertEqual(
            after_cancel.data[0]["remaining_capacity"],
            1,
        )
