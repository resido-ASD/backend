from decimal import Decimal

from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.service_requests.models import WorkReport


class MoneyField(serializers.DecimalField):
    def __init__(self, **kwargs):
        super().__init__(
            max_digits=14,
            decimal_places=2,
            coerce_to_string=False,
            **kwargs,
        )


class WorkReportInputSerializer(serializers.Serializer):
    amount = MoneyField(min_value=Decimal("0.01"), required=False)
    description = serializers.CharField(max_length=2000, trim_whitespace=True, required=False)
    status = serializers.ChoiceField(choices=WorkReport.Status.choices, required=False)


class WorkReportSerializer(serializers.ModelSerializer):
    amount = MoneyField(read_only=True)
    service_request_id = serializers.IntegerField(read_only=True)
    worker_id = serializers.IntegerField(read_only=True)
    status = serializers.CharField(read_only=True)
    closed_at = serializers.DateTimeField(read_only=True)
    closed_by_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = WorkReport
        fields = (
            "id",
            "service_request_id",
            "worker_id",
            "amount",
            "description",
            "status",
            "submitted_at",
            "created_at",
            "updated_at",
            "closed_at",
            "closed_by_id",
        )
        read_only_fields = fields


class WorkReportListSerializer(serializers.ModelSerializer):
    amount = MoneyField(read_only=True)
    service_request_id = serializers.IntegerField(
        source="service_request.id",
        read_only=True,
    )
    service_request_title = serializers.CharField(
        source="service_request.title",
        read_only=True,
    )
    building_id = serializers.IntegerField(
        source="service_request.building_id",
        read_only=True,
    )
    building_name = serializers.CharField(
        source="service_request.building.name",
        read_only=True,
    )
    worker_id = serializers.IntegerField(read_only=True)
    worker_username = serializers.CharField(
        source="worker.username",
        read_only=True,
    )
    worker_full_name = serializers.SerializerMethodField()
    status = serializers.CharField(read_only=True)
    closed_at = serializers.DateTimeField(read_only=True)
    closed_by_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = WorkReport
        fields = (
            "id",
            "service_request_id",
            "service_request_title",
            "building_id",
            "building_name",
            "worker_id",
            "worker_username",
            "worker_full_name",
            "amount",
            "description",
            "status",
            "submitted_at",
            "created_at",
            "updated_at",
            "closed_at",
            "closed_by_id",
        )
        read_only_fields = fields

    @extend_schema_field(serializers.CharField())
    def get_worker_full_name(self, obj):
        return f"{obj.worker.first_name} {obj.worker.last_name}".strip()


class WorkReportQuerySerializer(serializers.Serializer):
    ordering = serializers.ChoiceField(
        choices=("submitted_at", "-submitted_at", "amount", "-amount"),
        required=False,
        default="-submitted_at",
    )
