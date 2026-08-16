from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier

from django.contrib.auth import get_user_model
from django.db import close_old_connections
from django.test import TransactionTestCase
from django.utils import timezone

from apps.buildings.models import Building, Unit, UnitResident
from apps.reservations.exceptions import ReservationCapacityExceededError
from apps.reservations.models import Amenity, AmenitySession, Reservation
from apps.reservations.services.creation import create_reservation


class ConcurrentReservationTests(TransactionTestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            first_name="Building",
            last_name="Manager",
            email="concurrency-manager@example.com",
            username="concurrency_manager",
            role="manager",
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Concurrency Complex",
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
        self.residents = []

        for index in range(8):
            resident = User.objects.create_user(
                first_name="Concurrent",
                last_name=f"Resident {index}",
                email=f"concurrent-resident-{index}@example.com",
                username=f"concurrent_resident_{index}",
                role="resident",
                password="S3cure!Pass2026",
            )
            UnitResident.objects.create(
                unit=self.unit,
                resident=resident,
            )
            self.residents.append(resident)

        self.amenity = Amenity.objects.create(
            building=self.building,
            name="Small Pool",
            capacity=3,
        )
        self.start_time = timezone.now() + timedelta(days=1)
        self.end_time = self.start_time + timedelta(hours=1)
        self.session = AmenitySession.objects.create(
            amenity=self.amenity,
            start_time=self.start_time,
            end_time=self.end_time,
        )

    def attempt_reservation(self, user_id, barrier, session_id=None):
        User = get_user_model()
        close_old_connections()

        try:
            user = User.objects.get(pk=user_id)
            barrier.wait()
            create_reservation(
                user=user,
                session_id=session_id or self.session.id,
            )
            return "created"
        except ReservationCapacityExceededError:
            return "full"
        finally:
            close_old_connections()

    def test_concurrent_requests_never_exceed_capacity(self):
        barrier = Barrier(len(self.residents))

        with ThreadPoolExecutor(max_workers=len(self.residents)) as executor:
            results = list(
                executor.map(
                    lambda resident: self.attempt_reservation(
                        resident.id,
                        barrier,
                    ),
                    self.residents,
                )
            )

        confirmed_count = Reservation.objects.filter(
            amenity=self.amenity,
            status=Reservation.Status.CONFIRMED,
        ).count()

        self.assertEqual(results.count("created"), self.amenity.capacity)
        self.assertEqual(
            results.count("full"),
            len(self.residents) - self.amenity.capacity,
        )
        self.assertEqual(confirmed_count, self.amenity.capacity)

    def test_overlapping_sessions_share_amenity_capacity(self):
        overlapping_session = AmenitySession.objects.create(
            amenity=self.amenity,
            start_time=self.start_time + timedelta(minutes=30),
            end_time=self.end_time + timedelta(minutes=30),
        )
        barrier = Barrier(len(self.residents))

        with ThreadPoolExecutor(max_workers=len(self.residents)) as executor:
            futures = [
                executor.submit(
                    self.attempt_reservation,
                    resident.id,
                    barrier,
                    self.session.id if index % 2 == 0 else overlapping_session.id,
                )
                for index, resident in enumerate(self.residents)
            ]
            results = [future.result() for future in futures]

        confirmed_count = Reservation.objects.filter(
            amenity=self.amenity,
            status=Reservation.Status.CONFIRMED,
        ).count()

        self.assertEqual(results.count("created"), self.amenity.capacity)
        self.assertEqual(
            results.count("full"),
            len(self.residents) - self.amenity.capacity,
        )
        self.assertEqual(confirmed_count, self.amenity.capacity)
