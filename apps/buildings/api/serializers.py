from rest_framework import serializers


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
