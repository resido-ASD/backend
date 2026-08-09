from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.buildings.models import Building, Unit, UnitResident
from apps.reservations.exceptions import (
    ConflictingReservationError,
    ReservationCapacityExceededError,
    ReservationNotFoundError,
)
from apps.reservations.models import Amenity, AmenitySession, Reservation
from apps.reservations.services.cancellation import cancel_reservation
from apps.reservations.services.creation import create_reservation


class ReservationServiceTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            first_name="Building",
            last_name="Manager",
            email="reservation-manager@example.com",
            username="reservation_manager",
            role="manager",
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            first_name="First",
            last_name="Resident",
            email="reservation-resident@example.com",
            username="reservation_resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.other_resident = User.objects.create_user(
            first_name="Second",
            last_name="Resident",
            email="other-reservation-resident@example.com",
            username="other_reservation_resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Reservation Complex",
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

    def test_confirmed_overlap_consumes_capacity(self):
        Reservation.objects.create(
            amenity=self.amenity,
            session=self.session,
            user=self.resident,
            start_time=self.start_time,
            end_time=self.end_time,
        )

        with self.assertRaises(ReservationCapacityExceededError):
            create_reservation(
                user=self.other_resident,
                session_id=self.session.id,
            )

    def test_cancelled_overlap_does_not_consume_capacity(self):
        Reservation.objects.create(
            amenity=self.amenity,
            session=self.session,
            user=self.resident,
            start_time=self.start_time,
            end_time=self.end_time,
            status=Reservation.Status.CANCELLED,
        )

        reservation = create_reservation(
            user=self.other_resident,
            session_id=self.session.id,
        )

        self.assertEqual(reservation.status, Reservation.Status.CONFIRMED)

    def test_touching_time_ranges_do_not_overlap(self):
        Reservation.objects.create(
            amenity=self.amenity,
            session=self.session,
            user=self.resident,
            start_time=self.start_time,
            end_time=self.end_time,
        )

        touching_session = AmenitySession.objects.create(
            amenity=self.amenity,
            start_time=self.end_time,
            end_time=self.end_time + timedelta(hours=1),
        )
        reservation = create_reservation(
            user=self.resident,
            session_id=touching_session.id,
        )

        self.assertEqual(reservation.status, Reservation.Status.CONFIRMED)

    def test_resident_cannot_create_overlapping_reservations(self):
        Reservation.objects.create(
            amenity=self.amenity,
            session=self.session,
            user=self.resident,
            start_time=self.start_time,
            end_time=self.end_time,
        )
        self.amenity.capacity = 2
        self.amenity.save(update_fields=("capacity", "updated_at"))

        with self.assertRaises(ConflictingReservationError):
            create_reservation(
                user=self.resident,
                session_id=self.session.id,
            )

    def test_cancellation_changes_status_and_is_idempotent(self):
        reservation = Reservation.objects.create(
            amenity=self.amenity,
            session=self.session,
            user=self.resident,
            start_time=self.start_time,
            end_time=self.end_time,
        )

        cancelled = cancel_reservation(
            reservation_id=reservation.id,
            user=self.resident,
        )
        cancelled_again = cancel_reservation(
            reservation_id=reservation.id,
            user=self.resident,
        )

        self.assertEqual(cancelled.status, Reservation.Status.CANCELLED)
        self.assertEqual(
            cancelled_again.status,
            Reservation.Status.CANCELLED,
        )

    def test_resident_cannot_cancel_another_residents_reservation(self):
        reservation = Reservation.objects.create(
            amenity=self.amenity,
            session=self.session,
            user=self.resident,
            start_time=self.start_time,
            end_time=self.end_time,
        )

        with self.assertRaises(ReservationNotFoundError):
            cancel_reservation(
                reservation_id=reservation.id,
                user=self.other_resident,
            )

        reservation.refresh_from_db()
        self.assertEqual(reservation.status, Reservation.Status.CONFIRMED)
