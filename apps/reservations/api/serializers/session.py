from rest_framework import serializers

from apps.reservations.models import AmenitySession


class CreateAmenitySessionSerializer(serializers.Serializer):
    amenity_id = serializers.IntegerField(min_value=1)
    start_time = serializers.DateTimeField()
    end_time = serializers.DateTimeField()
    status = serializers.ChoiceField(
        choices=AmenitySession.Status.choices,
        default=AmenitySession.Status.ACTIVE,
    )

    def validate(self, attrs):
        if attrs["end_time"] <= attrs["start_time"]:
            raise serializers.ValidationError(
                {"end_time": "Session end time must be after its start time."},
            )

        return attrs


class UpdateAmenitySessionSerializer(serializers.Serializer):
    start_time = serializers.DateTimeField(required=False)
    end_time = serializers.DateTimeField(required=False)
    status = serializers.ChoiceField(
        choices=AmenitySession.Status.choices,
        required=False,
    )


class AmenitySessionSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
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

