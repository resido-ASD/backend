from django.utils import timezone
from rest_framework import serializers


class CreateReservationSerializer(serializers.Serializer):
    amenity_id = serializers.IntegerField(min_value=1)
    start_time = serializers.DateTimeField()
    end_time = serializers.DateTimeField()

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError(
                {
                    "end_time": (
                        "Reservation end time must be after its start time."
                    ),
                },
            )

        if attrs["start_time"] <= timezone.now():
            raise serializers.ValidationError(
                {
                    "start_time": "Reservation start time must be in the future.",
                },
            )

        return attrs

