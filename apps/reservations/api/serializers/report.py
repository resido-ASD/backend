from rest_framework import serializers

from apps.reservations.models import Reservation


class ReservationReportDetailSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    session_id = serializers.IntegerField(read_only=True)
    resident_id = serializers.IntegerField(read_only=True)
    resident_username = serializers.CharField(read_only=True)
    resident_full_name = serializers.CharField(read_only=True)
    start_time = serializers.DateTimeField(read_only=True)
    end_time = serializers.DateTimeField(read_only=True)
    status = serializers.ChoiceField(
        choices=Reservation.Status.choices,
        read_only=True,
    )
    created_at = serializers.DateTimeField(read_only=True)


class AmenityReservationReportSerializer(serializers.Serializer):
    amenity_id = serializers.IntegerField(read_only=True)
    amenity_name = serializers.CharField(read_only=True)
    capacity = serializers.IntegerField(read_only=True)
    ended_sessions_count = serializers.IntegerField(read_only=True)
    available_capacity_time_minutes = serializers.FloatField(read_only=True)
    reserved_capacity_time_minutes = serializers.FloatField(read_only=True)
    utilization_percentage = serializers.FloatField(read_only=True)
    total_reservations = serializers.IntegerField(read_only=True)
    confirmed_count = serializers.IntegerField(read_only=True)
    cancelled_count = serializers.IntegerField(read_only=True)
    attended_count = serializers.IntegerField(read_only=True)
    cancellation_percentage = serializers.FloatField(read_only=True)
    attendance_percentage = serializers.FloatField(read_only=True)
    reservation_details = ReservationReportDetailSerializer(
        many=True,
        read_only=True,
    )


class BuildingReservationReportSerializer(serializers.Serializer):
    building_id = serializers.IntegerField(read_only=True)
    building_name = serializers.CharField(read_only=True)
    amenities = AmenityReservationReportSerializer(many=True, read_only=True)


class ReservationReportSummarySerializer(serializers.Serializer):
    amenities_count = serializers.IntegerField(read_only=True)
    ended_sessions_count = serializers.IntegerField(read_only=True)
    total_reservations = serializers.IntegerField(read_only=True)
    confirmed_count = serializers.IntegerField(read_only=True)
    cancelled_count = serializers.IntegerField(read_only=True)
    attended_count = serializers.IntegerField(read_only=True)
    utilization_percentage = serializers.FloatField(read_only=True)
    cancellation_percentage = serializers.FloatField(read_only=True)
    attendance_percentage = serializers.FloatField(read_only=True)


class ManagerReservationReportSerializer(serializers.Serializer):
    generated_at = serializers.DateTimeField(read_only=True)
    summary = ReservationReportSummarySerializer(read_only=True)
    buildings = BuildingReservationReportSerializer(many=True, read_only=True)


class AttendanceReservationSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    session_id = serializers.IntegerField(read_only=True)
    amenity_id = serializers.IntegerField(read_only=True)
    amenity_name = serializers.CharField(
        source="amenity.name",
        read_only=True,
    )
    building_id = serializers.IntegerField(
        source="amenity.building_id",
        read_only=True,
    )
    resident_id = serializers.IntegerField(
        source="user_id",
        read_only=True,
    )
    resident_username = serializers.CharField(
        source="user.username",
        read_only=True,
    )
    start_time = serializers.DateTimeField(read_only=True)
    end_time = serializers.DateTimeField(read_only=True)
    status = serializers.ChoiceField(
        choices=Reservation.Status.choices,
        read_only=True,
    )
    updated_at = serializers.DateTimeField(read_only=True)
