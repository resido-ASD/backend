from rest_framework import serializers


class ReservationSerializer(serializers.Serializer):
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
    building_name = serializers.CharField(
        source="amenity.building.name",
        read_only=True,
    )
    start_time = serializers.DateTimeField(read_only=True)
    end_time = serializers.DateTimeField(read_only=True)
    status = serializers.CharField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)
