from rest_framework import serializers

from apps.accounts.api.serializers.user import UserSummarySerializer
from apps.service_requests.models import ServiceRequest


class BuildingSummarySerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(read_only=True)


class UnitSummarySerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    unit_number = serializers.CharField(read_only=True)


class WorkerTaskSerializer(serializers.ModelSerializer):
    building = BuildingSummarySerializer(read_only=True)
    unit = UnitSummarySerializer(read_only=True, allow_null=True)
    resident = UserSummarySerializer(read_only=True)
    payment_method = serializers.CharField(
        source="service_cost.payment_method",
        read_only=True,
        allow_null=True,
        default=None,
    )

    class Meta:
        model = ServiceRequest
        fields = (
            "id",
            "title",
            "description",
            "status",
            "building",
            "unit",
            "resident",
            "payment_method",
            "assigned_at",
            "completed_at",
            "created_at",
            "updated_at",
        )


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
    payment_method = serializers.CharField(
        source="service_cost.payment_method",
        read_only=True,
        allow_null=True,
        default=None,
    )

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
