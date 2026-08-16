from decimal import Decimal

from rest_framework import serializers

from apps.financials.models import (
    BillingPeriod,
    ChargePayment,
    PaymentMethod,
    ServiceCost,
    UnitCharge,
)


class MoneyField(serializers.DecimalField):
    def __init__(self, **kwargs):
        super().__init__(
            max_digits=14,
            decimal_places=2,
            coerce_to_string=False,
            **kwargs,
        )


class SettlementInputSerializer(serializers.Serializer):
    amount = MoneyField(min_value=Decimal("0.01"))
    payment_method = serializers.ChoiceField(choices=PaymentMethod.choices)


class WalletCreditInputSerializer(serializers.Serializer):
    amount = MoneyField(min_value=Decimal("0.01"))
    description = serializers.CharField(max_length=255, required=False, allow_blank=True)


class MonthlyChargeInputSerializer(serializers.Serializer):
    amount = MoneyField(min_value=Decimal("0.01"))
    title = serializers.CharField(max_length=200)
    billing_period_id = serializers.IntegerField(required=False, min_value=1)
    unit_ids = serializers.ListField(child=serializers.IntegerField(min_value=1), required=False, allow_empty=False)


class ChargePaymentInputSerializer(serializers.Serializer):
    use_wallet = serializers.BooleanField(required=False, default=False)


class UnitAllocationSerializer(serializers.Serializer):
    unit_id = serializers.IntegerField()
    unit_number = serializers.CharField()
    amount = MoneyField()


class SettlementPreviewSerializer(serializers.Serializer):
    service_request_id = serializers.IntegerField()
    amount = MoneyField()
    payment_method = serializers.CharField()
    billing_period_id = serializers.IntegerField(allow_null=True)
    billing_period_label = serializers.CharField(allow_null=True)
    allocations = UnitAllocationSerializer(many=True)
    wallet_balance = MoneyField()
    wallet_balance_after = MoneyField()
    can_settle = serializers.BooleanField()


class ServiceCostSerializer(serializers.ModelSerializer):
    amount = MoneyField(read_only=True)

    class Meta:
        model = ServiceCost
        fields = (
            "id",
            "service_request_id",
            "amount",
            "payment_method",
            "billing_period_id",
            "settled_by_id",
            "settled_at",
            "created_at",
        )
        read_only_fields = fields


class ChargeQuerySerializer(serializers.Serializer):
    period_status = serializers.ChoiceField(
        choices=BillingPeriod.Status.choices,
        required=False,
    )
    ordering = serializers.ChoiceField(
        choices=("created_at", "-created_at", "amount", "-amount"),
        required=False,
        default="-created_at",
    )


class PaymentHistoryQuerySerializer(serializers.Serializer):
    page = serializers.IntegerField(required=False, min_value=1)
    page_size = serializers.IntegerField(required=False, min_value=1, max_value=100)
    ordering = serializers.ChoiceField(
        choices=("paid_at", "-paid_at", "amount", "-amount"),
        required=False,
        default="-paid_at",
    )


class UnitChargeSerializer(serializers.ModelSerializer):
    amount = MoneyField(read_only=True)
    service_request_id = serializers.IntegerField(read_only=True, allow_null=True)
    period_label = serializers.CharField(
        source="billing_period.label",
        read_only=True,
    )
    period_status = serializers.CharField(
        source="billing_period.status",
        read_only=True,
    )
    unit_id = serializers.IntegerField(read_only=True)
    unit_number = serializers.CharField(source="unit.unit_number", read_only=True)

    class Meta:
        model = UnitCharge
        fields = (
            "id",
            "title",
            "amount",
            "payment_method",
            "service_request_id",
            "period_label",
            "period_status",
            "unit_id",
            "unit_number",
            "status",
            "paid_at",
            "created_at",
        )
        read_only_fields = fields


class ChargePaymentSerializer(serializers.ModelSerializer):
    amount = MoneyField(read_only=True)
    charge = UnitChargeSerializer(read_only=True)

    class Meta:
        model = ChargePayment
        fields = (
            "id",
            "reference",
            "provider",
            "amount",
            "paid_at",
            "charge",
        )
        read_only_fields = fields


class PaginatedPaymentHistorySerializer(serializers.Serializer):
    count = serializers.IntegerField()
    next = serializers.URLField(allow_null=True)
    previous = serializers.URLField(allow_null=True)
    results = ChargePaymentSerializer(many=True)


class BuildingWalletSerializer(serializers.Serializer):
    building_id = serializers.IntegerField()
    building_name = serializers.CharField()
    balance = MoneyField()


class UserWalletSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    balance = MoneyField()


class MonthlyChargeResultSerializer(serializers.ModelSerializer):
    amount = MoneyField(read_only=True)
    unit_id = serializers.IntegerField(read_only=True)
    billing_period_id = serializers.IntegerField(read_only=True)

    class Meta:
        model = UnitCharge
        fields = ("id", "unit_id", "billing_period_id", "title", "amount", "payment_method", "status", "created_at")
        read_only_fields = fields
