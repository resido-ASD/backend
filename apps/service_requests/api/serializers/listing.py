from rest_framework import serializers

from apps.accounts.api.serializers.user import UserSummarySerializer


class ServiceRequestListSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    title = serializers.CharField(read_only=True)
    description = serializers.CharField(read_only=True)
    status = serializers.CharField(read_only=True)

    resident = UserSummarySerializer(read_only=True)
    assigned_worker = UserSummarySerializer(
        read_only=True,
        allow_null=True,
    )

    building_id = serializers.IntegerField(read_only=True)
    unit_id = serializers.IntegerField(
        read_only=True,
        allow_null=True,
    )

    payment_method = serializers.CharField(
        source="service_cost.payment_method",
        read_only=True,
        allow_null=True,
        default=None,
    )

    created_at = serializers.DateTimeField(read_only=True)
    updated_at = serializers.DateTimeField(read_only=True)
