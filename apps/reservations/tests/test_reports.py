from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.buildings.models import Building, Unit, UnitResident
from apps.reservations.models import Amenity, AmenitySession, Reservation
from apps.reservations.selectors.reports import (
    get_reservation_report_for_manager,
)


class ManagerReservationReportTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="report_manager",
            email="report-manager@example.com",
            first_name="Report",
            last_name="Manager",
            role="manager",
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.other_manager = User.objects.create_user(
            username="other_report_manager",
            email="other-report-manager@example.com",
            first_name="Other",
            last_name="Manager",
            role="manager",
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            username="report_resident",
            email="report-resident@example.com",
            first_name="Report",
            last_name="Resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Report Building",
            address="Main Street",
            manager=self.manager,
            total_floors=2,
            total_units=4,
        )
        self.other_building = Building.objects.create(
            name="Other Report Building",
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
            name="Other Gym",
            capacity=1,
        )
        now = timezone.now()
        self.one_hour_session = AmenitySession.objects.create(
            amenity=self.amenity,
            start_time=now - timedelta(hours=4),
            end_time=now - timedelta(hours=3),
        )
        self.two_hour_session = AmenitySession.objects.create(
            amenity=self.amenity,
            start_time=now - timedelta(hours=3),
            end_time=now - timedelta(hours=1),
        )
        self.attended_reservation = self.create_reservation(
            self.one_hour_session,
            Reservation.Status.ATTENDED,
        )
        self.cancelled_reservation = self.create_reservation(
            self.one_hour_session,
            Reservation.Status.CANCELLED,
        )
        self.confirmed_reservation = self.create_reservation(
            self.two_hour_session,
            Reservation.Status.CONFIRMED,
        )
        other_session = AmenitySession.objects.create(
            amenity=self.other_amenity,
            start_time=now - timedelta(hours=2),
            end_time=now - timedelta(hours=1),
        )
        self.create_reservation(
            other_session,
            Reservation.Status.ATTENDED,
            amenity=self.other_amenity,
        )
        self.report_url = reverse("reservations:manager-report")
        self.client = APIClient()

    def create_reservation(self, session, reservation_status, amenity=None):
        return Reservation.objects.create(
            amenity=amenity or self.amenity,
            session=session,
            user=self.resident,
            start_time=session.start_time,
            end_time=session.end_time,
            status=reservation_status,
        )

    def test_report_calculations_and_reservation_details(self):
        self.client.force_authenticate(self.manager)

        response = self.client.get(self.report_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["buildings"]), 1)
        self.assertEqual(
            response.data["buildings"][0]["building_id"],
            self.building.id,
        )
        amenity_report = response.data["buildings"][0]["amenities"][0]
        self.assertEqual(amenity_report["ended_sessions_count"], 2)
        self.assertEqual(amenity_report["total_reservations"], 3)
        self.assertEqual(amenity_report["confirmed_count"], 1)
        self.assertEqual(amenity_report["cancelled_count"], 1)
        self.assertEqual(amenity_report["attended_count"], 1)
        self.assertEqual(amenity_report["utilization_percentage"], 50.0)
        self.assertEqual(amenity_report["cancellation_percentage"], 33.33)
        self.assertEqual(amenity_report["attendance_percentage"], 33.33)
        self.assertEqual(len(amenity_report["reservation_details"]), 3)

    def test_report_includes_reservations_for_past_and_future_sessions(self):
        future_session = AmenitySession.objects.create(
            amenity=self.amenity,
            start_time=timezone.now() + timedelta(hours=1),
            end_time=timezone.now() + timedelta(hours=2),
        )
        future_reservation = self.create_reservation(
            future_session,
            Reservation.Status.CONFIRMED,
        )
        self.client.force_authenticate(self.manager)

        response = self.client.get(self.report_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        amenity_report = response.data["buildings"][0]["amenities"][0]
        reservation_ids = {
            reservation["id"]
            for reservation in amenity_report["reservation_details"]
        }
        self.assertIn(future_reservation.id, reservation_ids)
        self.assertIn(self.attended_reservation.id, reservation_ids)
        self.assertEqual(amenity_report["total_reservations"], 4)
        self.assertEqual(amenity_report["ended_sessions_count"], 2)
        self.assertEqual(amenity_report["utilization_percentage"], 50.0)

    def test_report_is_scoped_to_manager_and_denies_other_roles(self):
        self.client.force_authenticate(self.other_manager)
        other_manager_response = self.client.get(self.report_url)

        self.assertEqual(other_manager_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(other_manager_response.data["buildings"]), 1)
        self.assertEqual(
            other_manager_response.data["buildings"][0]["building_id"],
            self.other_building.id,
        )

        self.client.force_authenticate(self.resident)
        resident_response = self.client.get(self.report_url)
        self.assertEqual(resident_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_report_uses_constant_number_of_queries(self):
        with self.assertNumQueries(3):
            report = get_reservation_report_for_manager(manager=self.manager)

        self.assertEqual(report["summary"]["total_reservations"], 3)

    def test_manager_marks_own_ended_reservation_attended_idempotently(self):
        attendance_url = reverse(
            "reservations:mark-attended",
            args=[self.confirmed_reservation.id],
        )
        self.client.force_authenticate(self.manager)

        first_response = self.client.patch(attendance_url)
        second_response = self.client.patch(attendance_url)

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.confirmed_reservation.refresh_from_db()
        self.assertEqual(
            self.confirmed_reservation.status,
            Reservation.Status.ATTENDED,
        )

    def test_manager_cannot_mark_another_buildings_reservation_attended(self):
        attendance_url = reverse(
            "reservations:mark-attended",
            args=[self.confirmed_reservation.id],
        )
        self.client.force_authenticate(self.other_manager)

        response = self.client.patch(attendance_url)

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
        self.confirmed_reservation.refresh_from_db()
        self.assertEqual(
            self.confirmed_reservation.status,
            Reservation.Status.CONFIRMED,
        )

    def test_attendance_requires_ended_confirmed_reservation(self):
        future_session = AmenitySession.objects.create(
            amenity=self.amenity,
            start_time=timezone.now() + timedelta(hours=1),
            end_time=timezone.now() + timedelta(hours=2),
        )
        future_reservation = self.create_reservation(
            future_session,
            Reservation.Status.CONFIRMED,
        )
        self.client.force_authenticate(self.manager)

        future_response = self.client.patch(
            reverse("reservations:mark-attended", args=[future_reservation.id]),
        )
        cancelled_response = self.client.patch(
            reverse(
                "reservations:mark-attended",
                args=[self.cancelled_reservation.id],
            ),
        )

        self.assertEqual(future_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(
            cancelled_response.status_code,
            status.HTTP_400_BAD_REQUEST,
        )

    def test_attended_reservation_cannot_be_cancelled_by_resident(self):
        self.client.force_authenticate(self.resident)

        response = self.client.patch(
            reverse(
                "reservations:cancel",
                args=[self.attended_reservation.id],
            ),
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.attended_reservation.refresh_from_db()
        self.assertEqual(
            self.attended_reservation.status,
            Reservation.Status.ATTENDED,
        )
