from collections import Counter
from datetime import timedelta

from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import Prefetch, Q
from django.utils import timezone

from apps.reservations.models import Amenity, AmenitySession, Reservation


def _percentage(numerator: float, denominator: float) -> float:
    if denominator == 0:
        return 0.0

    return round((numerator / denominator) * 100, 2)


def _duration_minutes(duration: timedelta) -> float:
    return duration.total_seconds() / 60


def get_reservation_report_for_manager(
    *,
    manager: AbstractBaseUser,
) -> dict:
    generated_at = timezone.now()
    report_reservations = Reservation.objects.select_related("user").order_by(
        "-created_at",
    )
    report_sessions = (
        AmenitySession.objects.filter(
            Q(status=AmenitySession.Status.ACTIVE)
            | Q(reservations__isnull=False),
        )
        .distinct()
        .prefetch_related(
            Prefetch(
                "reservations",
                queryset=report_reservations,
                to_attr="report_reservations",
            ),
        )
        .order_by("start_time")
    )
    amenities = (
        Amenity.objects.filter(building__manager=manager)
        .select_related("building")
        .prefetch_related(
            Prefetch(
                "sessions",
                queryset=report_sessions,
                to_attr="report_sessions",
            ),
        )
        .order_by("building__name", "name")
    )

    buildings_by_id: dict[int, dict] = {}
    summary_counts = Counter()
    summary_available_minutes = 0.0
    summary_reserved_minutes = 0.0

    for amenity in amenities:
        status_counts = Counter()
        reservation_details = []
        available_minutes = 0.0
        reserved_minutes = 0.0
        ended_sessions_count = 0

        for session in amenity.report_sessions:
            session_minutes = _duration_minutes(
                session.end_time - session.start_time,
            )
            session_has_ended = session.end_time <= generated_at

            if session_has_ended:
                ended_sessions_count += 1
                available_minutes += session_minutes * amenity.capacity

            for reservation in session.report_reservations:
                status_counts[reservation.status] += 1
                if (
                    session_has_ended
                    and reservation.status != Reservation.Status.CANCELLED
                ):
                    reserved_minutes += session_minutes

                reservation_details.append(
                    {
                        "id": reservation.id,
                        "session_id": reservation.session_id,
                        "resident_id": reservation.user_id,
                        "resident_username": reservation.user.username,
                        "resident_full_name": reservation.user.get_full_name(),
                        "start_time": reservation.start_time,
                        "end_time": reservation.end_time,
                        "status": reservation.status,
                        "created_at": reservation.created_at,
                    },
                )

        total_reservations = sum(status_counts.values())
        confirmed_count = status_counts[Reservation.Status.CONFIRMED]
        cancelled_count = status_counts[Reservation.Status.CANCELLED]
        attended_count = status_counts[Reservation.Status.ATTENDED]

        amenity_report = {
            "amenity_id": amenity.id,
            "amenity_name": amenity.name,
            "capacity": amenity.capacity,
            "ended_sessions_count": ended_sessions_count,
            "available_capacity_time_minutes": round(available_minutes, 2),
            "reserved_capacity_time_minutes": round(reserved_minutes, 2),
            "utilization_percentage": _percentage(
                reserved_minutes,
                available_minutes,
            ),
            "total_reservations": total_reservations,
            "confirmed_count": confirmed_count,
            "cancelled_count": cancelled_count,
            "attended_count": attended_count,
            "cancellation_percentage": _percentage(
                cancelled_count,
                total_reservations,
            ),
            "attendance_percentage": _percentage(
                attended_count,
                total_reservations,
            ),
            "reservation_details": reservation_details,
        }

        building_report = buildings_by_id.setdefault(
            amenity.building_id,
            {
                "building_id": amenity.building_id,
                "building_name": amenity.building.name,
                "amenities": [],
            },
        )
        building_report["amenities"].append(amenity_report)

        summary_counts.update(status_counts)
        summary_counts["amenities"] += 1
        summary_counts["sessions"] += ended_sessions_count
        summary_available_minutes += available_minutes
        summary_reserved_minutes += reserved_minutes

    total_reservations = sum(
        summary_counts[status]
        for status in Reservation.Status.values
    )

    return {
        "generated_at": generated_at,
        "summary": {
            "amenities_count": summary_counts["amenities"],
            "ended_sessions_count": summary_counts["sessions"],
            "total_reservations": total_reservations,
            "confirmed_count": summary_counts[Reservation.Status.CONFIRMED],
            "cancelled_count": summary_counts[Reservation.Status.CANCELLED],
            "attended_count": summary_counts[Reservation.Status.ATTENDED],
            "utilization_percentage": _percentage(
                summary_reserved_minutes,
                summary_available_minutes,
            ),
            "cancellation_percentage": _percentage(
                summary_counts[Reservation.Status.CANCELLED],
                total_reservations,
            ),
            "attendance_percentage": _percentage(
                summary_counts[Reservation.Status.ATTENDED],
                total_reservations,
            ),
        },
        "buildings": list(buildings_by_id.values()),
    }
