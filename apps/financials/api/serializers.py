from decimal import Decimal

from rest_framework import serializers

from apps.financials.models import PaymentMethod, ServiceCost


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
