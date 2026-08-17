from rest_framework import serializers

from apps.buildings.models import ResidencyRequest


class RegistrationUnitOptionSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    unit_number = serializers.CharField(read_only=True)
    floor_number = serializers.IntegerField(read_only=True)
    occupancy_status = serializers.CharField(read_only=True)


class RegistrationBuildingOptionSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)
    address = serializers.CharField(read_only=True)
    postal_code = serializers.CharField(read_only=True)
    units = RegistrationUnitOptionSerializer(
        source="registration_units",
        many=True,
        read_only=True,
    )


class ManagerResidencyRequestSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    resident_id = serializers.IntegerField(read_only=True)
    resident_username = serializers.CharField(
        source="resident.username",
        read_only=True,
    )
    resident_first_name = serializers.CharField(
        source="resident.first_name",
        read_only=True,
    )
    resident_last_name = serializers.CharField(
        source="resident.last_name",
        read_only=True,
    )
    resident_email = serializers.EmailField(
        source="resident.email",
        read_only=True,
    )
    unit_id = serializers.IntegerField(read_only=True)
    unit_number = serializers.CharField(
        source="unit.unit_number",
        read_only=True,
    )
    building_id = serializers.IntegerField(
        source="unit.building_id",
        read_only=True,
    )
    building_name = serializers.CharField(
        source="unit.building.name",
        read_only=True,
    )
    status = serializers.ChoiceField(
        choices=ResidencyRequest.Status.choices,
        read_only=True,
    )
    reviewed_by_id = serializers.IntegerField(
        read_only=True,
        allow_null=True,
    )
    reviewer_username = serializers.CharField(
        source="reviewed_by.username",
        read_only=True,
        allow_null=True,
    )
    reviewed_at = serializers.DateTimeField(
        read_only=True,
        allow_null=True,
    )
    review_note = serializers.CharField(read_only=True)
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)


class ReviewResidencyRequestSerializer(serializers.Serializer):
    review_note = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
    )
