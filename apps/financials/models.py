import uuid

from django.conf import settings
from django.db import models
from django.db.models import F, Q

from apps.buildings.models import Building, Unit
from apps.service_requests.models import ServiceRequest


class PaymentMethod(models.TextChoices):
    EQUAL_SPLIT = "split_equally", "Split equally among units"
    REQUESTING_UNIT = "requester_charge", "Charge requesting unit"
    BUILDING_WALLET = "building_wallet", "Building wallet"
    MONTHLY_CHARGE = "monthly_charge", "Monthly charge"


class UserWallet(models.Model):
    """Personal prepaid wallet for a manager or resident."""
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="financial_wallet"
    )
    balance = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.CheckConstraint(check=Q(balance__gte=0), name="user_wallet_balance_non_negative")]


class UserWalletTransaction(models.Model):
    class Type(models.TextChoices):
        CREDIT = "credit", "Credit"
        DEBIT = "debit", "Debit"

    wallet = models.ForeignKey(UserWallet, on_delete=models.PROTECT, related_name="transactions")
    transaction_type = models.CharField(max_length=10, choices=Type.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    balance_after = models.DecimalField(max_digits=14, decimal_places=2)
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-id")
        constraints = [
            models.CheckConstraint(check=Q(amount__gt=0), name="user_wallet_transaction_amount_positive"),
            models.CheckConstraint(check=Q(balance_after__gte=0), name="user_wallet_transaction_balance_non_negative"),
        ]


class BuildingWallet(models.Model):
    building = models.OneToOneField(
        Building,
        on_delete=models.CASCADE,
        related_name="wallet",
    )
    balance = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                check=Q(balance__gte=0),
                name="building_wallet_balance_non_negative",
            ),
        ]

    def __str__(self):
        return f"Wallet of {self.building}"


class BillingPeriod(models.Model):
    class Status(models.TextChoices):
        CURRENT = "current", "Current"
        NEXT = "next", "Next"
        CLOSED = "closed", "Closed"

    building = models.ForeignKey(
        Building,
        on_delete=models.PROTECT,
        related_name="billing_periods",
    )
    label = models.CharField(max_length=100)
    starts_on = models.DateField()
    ends_on = models.DateField()
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.NEXT,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-starts_on", "-id")
        constraints = [
            models.UniqueConstraint(
                fields=("building", "starts_on", "ends_on"),
                name="unique_billing_period_per_building",
            ),
            models.UniqueConstraint(
                fields=("building",),
                condition=Q(status="current"),
                name="one_current_billing_period_per_building",
            ),
            models.UniqueConstraint(
                fields=("building",),
                condition=Q(status="next"),
                name="one_next_billing_period_per_building",
            ),
            models.CheckConstraint(
                check=Q(ends_on__gte=F("starts_on")),
                name="billing_period_end_not_before_start",
            ),
        ]

    def __str__(self):
        return f"{self.building} - {self.label}"


class ServiceCost(models.Model):
    service_request = models.OneToOneField(
        ServiceRequest,
        on_delete=models.PROTECT,
        related_name="service_cost",
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    payment_method = models.CharField(max_length=30, choices=PaymentMethod.choices)
    billing_period = models.ForeignKey(
        BillingPeriod,
        on_delete=models.PROTECT,
        related_name="service_costs",
        null=True,
        blank=True,
    )
    settled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="settled_service_costs",
        limit_choices_to={"role": "manager"},
    )
    settled_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-settled_at", "-id")
        constraints = [
            models.CheckConstraint(
                check=Q(amount__gt=0),
                name="service_cost_amount_positive",
            ),
        ]


class UnitCharge(models.Model):
    class Status(models.TextChoices):
        UNPAID = "unpaid", "Unpaid"
        PAID = "paid", "Paid"

    unit = models.ForeignKey(
        Unit,
        on_delete=models.PROTECT,
        related_name="financial_charges",
    )
    service_cost = models.ForeignKey(
        ServiceCost,
        on_delete=models.PROTECT,
        related_name="unit_charges", null=True, blank=True,
    )
    billing_period = models.ForeignKey(
        BillingPeriod,
        on_delete=models.PROTECT,
        related_name="unit_charges",
    )
    title = models.CharField(max_length=200)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    payment_method = models.CharField(max_length=30, choices=PaymentMethod.choices)
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.UNPAID,
    )
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at", "-id")
        constraints = [
            models.CheckConstraint(
                check=Q(amount__gt=0),
                name="unit_charge_amount_positive",
            ),
            models.UniqueConstraint(
                fields=("unit", "service_cost"),
                name="unique_unit_charge_per_service_cost",
            ),
        ]

    @property
    def service_request_id(self):
        return self.service_cost.service_request_id if self.service_cost_id else None


class ChargePayment(models.Model):
    charge = models.OneToOneField(
        UnitCharge,
        on_delete=models.PROTECT,
        related_name="payment",
    )
    paid_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="charge_payments",
        null=True, blank=True,
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    provider = models.CharField(max_length=30, default="mock_gateway")
    reference = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    paid_at = models.DateTimeField()

    class Meta:
        ordering = ("-paid_at", "-id")
        constraints = [
            models.CheckConstraint(
                check=Q(amount__gt=0),
                name="charge_payment_amount_positive",
            ),
        ]


class WalletTransaction(models.Model):
    class Type(models.TextChoices):
        CREDIT = "credit", "Credit"
        DEBIT = "debit", "Debit"

    wallet = models.ForeignKey(
        BuildingWallet,
        on_delete=models.PROTECT,
        related_name="transactions",
    )
    service_cost = models.OneToOneField(
        ServiceCost,
        on_delete=models.PROTECT,
        related_name="wallet_transaction",
        null=True,
        blank=True,
    )
    transaction_type = models.CharField(max_length=10, choices=Type.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    balance_after = models.DecimalField(max_digits=14, decimal_places=2)
    description = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-id")
        constraints = [
            models.CheckConstraint(
                check=Q(amount__gt=0),
                name="wallet_transaction_amount_positive",
            ),
            models.CheckConstraint(
                check=Q(balance_after__gte=0),
                name="wallet_transaction_balance_non_negative",
            ),
        ]
