from datetime import datetime

from rest_framework import serializers


class AmenityAvailabilityQuerySerializer(serializers.Serializer):
    start_time = serializers.DateTimeField()
    end_time = serializers.DateTimeField()

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError(
                {
                    "end_time": (
                        "Session end time must be after its start time."
                    ),
                },
            )

        return attrs


class AmenityAvailabilitySerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
    building_id = serializers.IntegerField(read_only=True)
    building_name = serializers.CharField(
        source="building.name",
        read_only=True,
    )
    capacity = serializers.IntegerField(read_only=True)
    confirmed_reservations = serializers.IntegerField(read_only=True)
    remaining_capacity = serializers.IntegerField(read_only=True)
    start_time = serializers.SerializerMethodField()
    end_time = serializers.SerializerMethodField()

    def get_start_time(self, obj) -> datetime:
        return self.context["start_time"]

    def get_end_time(self, obj) -> datetime:
        return self.context["end_time"]
