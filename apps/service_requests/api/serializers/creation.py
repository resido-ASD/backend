from rest_framework import serializers


class CreateServiceRequestSerializer(serializers.Serializer):
    title = serializers.CharField(
        max_length=200,
        allow_blank=False,
        trim_whitespace=True,
    )
    description = serializers.CharField(
        allow_blank=False,
        trim_whitespace=True,
    )
    building_id = serializers.IntegerField(
        min_value=1,
    )
    unit_id = serializers.IntegerField(
        min_value=1,
        required=False,
        allow_null=True,
    )