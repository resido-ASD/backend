from rest_framework import serializers


class AmenityAvailabilitySerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    amenity_id = serializers.IntegerField(read_only=True)
    amenity_name = serializers.CharField(
        source="amenity.name",
        read_only=True,
    )
    description = serializers.CharField(
        source="amenity.description",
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
    capacity = serializers.IntegerField(
        source="amenity.capacity",
        read_only=True,
    )
    status = serializers.CharField(read_only=True)
    confirmed_reservations = serializers.IntegerField(read_only=True)
    remaining_capacity = serializers.IntegerField(read_only=True)
    start_time = serializers.DateTimeField(read_only=True)
    end_time = serializers.DateTimeField(read_only=True)
