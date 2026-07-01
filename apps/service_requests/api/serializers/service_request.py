from rest_framework import serializers


class ServiceRequestDetailSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)

    resident_id = serializers.IntegerField(read_only=True)
    building_id = serializers.IntegerField(read_only=True)
    unit_id = serializers.IntegerField(
        read_only=True,
        allow_null=True,
    )

    assigned_worker_id = serializers.IntegerField(
        read_only=True,
        allow_null=True,
    )
    assigned_by_id = serializers.IntegerField(
        read_only=True,
        allow_null=True,
    )

    status = serializers.CharField(read_only=True)

    assigned_at = serializers.DateTimeField(
        read_only=True,
        allow_null=True,
    )
    completed_at = serializers.DateTimeField(
        read_only=True,
        allow_null=True,
    )
    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)