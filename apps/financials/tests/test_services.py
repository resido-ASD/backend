from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.buildings.models import Building, Unit, UnitResident
from apps.financials.exceptions import (
    BillingPeriodAlreadyExistsError,
    BillingPeriodOverlapError,
    FinancialAccessDeniedError,
    InsufficientWalletBalanceError,
    InvalidBillingPeriodDatesError,
    NextBillingPeriodNotFoundError,
    RequestingUnitRequiredError,
    ServiceCostAlreadySettledError,
    ServiceRequestNotCompletedError,
    WalletCreditAmountError,
)
from apps.financials.models import (
    BillingPeriod,
    BuildingWallet,
    PaymentMethod,
    ServiceCost,
    UnitCharge,
    WalletTransaction,
)
from apps.financials.services import (
    allocate_equally,
    create_billing_period,
    credit_building_wallet,
    promote_next_billing_period,
    settle_service_cost,
)
from apps.service_requests.models import ServiceRequest


class FinancialAllocationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="manager",
            email="manager@example.com",
            first_name="Building",
            last_name="Manager",
            role="manager",
        )
        self.other_manager = User.objects.create_user(
            username="other-manager",
            email="other-manager@example.com",
            first_name="Other",
            last_name="Manager",
            role="manager",
        )
        self.resident = User.objects.create_user(
            username="resident",
            email="resident@example.com",
            first_name="Unit",
            last_name="Resident",
            role="resident",
        )
        self.worker = User.objects.create_user(
            username="worker",
            email="worker@example.com",
            first_name="Service",
            last_name="Worker",
            role="service_worker",
        )
        self.building = Building.objects.create(
            name="Sunrise",
            address="Main Street",
            manager=self.manager,
            total_floors=3,
            total_units=3,
        )
        self.units = [
            Unit.objects.create(
                building=self.building,
                unit_number=str(number),
                floor_number=1,
            )
            for number in range(1, 4)
        ]
        UnitResident.objects.create(
            unit=self.units[0],
            resident=self.resident,
            is_primary=True,
        )
        self.billing_period = BillingPeriod.objects.create(
            building=self.building,
            label="August 2026",
            starts_on=date(2026, 8, 1),
            ends_on=date(2026, 8, 31),
            status=BillingPeriod.Status.NEXT,
        )
        self.current_billing_period = BillingPeriod.objects.create(
            building=self.building,
            label="July 2026",
            starts_on=date(2026, 7, 1),
            ends_on=date(2026, 7, 31),
            status=BillingPeriod.Status.CURRENT,
        )
        self.request = ServiceRequest.objects.create(
            title="Plumbing repair",
            description="The work is complete.",
            resident=self.resident,
            building=self.building,
            unit=self.units[0],
            assigned_worker=self.worker,
            assigned_by=self.manager,
            assigned_at=timezone.now(),
            completed_at=timezone.now(),
            status=ServiceRequest.Status.COMPLETED,
        )

    def test_equal_allocation_preserves_non_divisible_total(self):
        allocations = allocate_equally(
            amount=Decimal("100.00"),
            unit_ids=[self.units[2].id, self.units[0].id, self.units[1].id],
        )
        self.assertEqual(
            [amount for _, amount in allocations],
            [Decimal("33.34"), Decimal("33.33"), Decimal("33.33")],
        )
        self.assertEqual(
            sum(amount for _, amount in allocations),
            Decimal("100.00"),
        )

    def test_equal_split_creates_one_charge_for_each_unit(self):
        settle_service_cost(
            service_request_id=self.request.id,
            manager=self.manager,
            amount=Decimal("100.00"),
            payment_method=PaymentMethod.EQUAL_SPLIT,
        )
        self.assertEqual(UnitCharge.objects.count(), 3)
        self.assertFalse(
            UnitCharge.objects.exclude(billing_period=self.billing_period).exists()
        )
        self.assertFalse(
            UnitCharge.objects.filter(
                billing_period=self.current_billing_period
            ).exists()
        )
        self.assertEqual(
            sum(UnitCharge.objects.values_list("amount", flat=True)),
            Decimal("100.00"),
        )

    def test_requesting_unit_method_charges_only_that_unit(self):
        settle_service_cost(
            service_request_id=self.request.id,
            manager=self.manager,
            amount=Decimal("75.00"),
            payment_method=PaymentMethod.REQUESTING_UNIT,
        )
        charge = UnitCharge.objects.get()
        self.assertEqual(charge.unit, self.units[0])
        self.assertEqual(charge.amount, Decimal("75.00"))
        self.assertEqual(charge.billing_period, self.billing_period)

    def test_requesting_unit_method_rejects_common_area_request(self):
        self.request.unit = None
        self.request.save(update_fields=("unit",))
        with self.assertRaises(RequestingUnitRequiredError):
            settle_service_cost(
                service_request_id=self.request.id,
                manager=self.manager,
                amount=Decimal("75.00"),
                payment_method=PaymentMethod.REQUESTING_UNIT,
            )
        self.assertFalse(ServiceCost.objects.exists())

    def test_wallet_method_debits_wallet_and_records_transaction(self):
        wallet = BuildingWallet.objects.create(
            building=self.building,
            balance=Decimal("200.00"),
        )
        settle_service_cost(
            service_request_id=self.request.id,
            manager=self.manager,
            amount=Decimal("80.00"),
            payment_method=PaymentMethod.BUILDING_WALLET,
        )
        wallet.refresh_from_db()
        transaction_record = WalletTransaction.objects.get()
        self.assertEqual(wallet.balance, Decimal("120.00"))
        self.assertEqual(transaction_record.balance_after, Decimal("120.00"))
        self.assertFalse(UnitCharge.objects.exists())

    def test_insufficient_wallet_balance_rolls_back_everything(self):
        BuildingWallet.objects.create(
            building=self.building,
            balance=Decimal("10.00"),
        )
        with self.assertRaises(InsufficientWalletBalanceError):
            settle_service_cost(
                service_request_id=self.request.id,
                manager=self.manager,
                amount=Decimal("80.00"),
                payment_method=PaymentMethod.BUILDING_WALLET,
            )
        self.assertFalse(ServiceCost.objects.exists())
        self.assertFalse(WalletTransaction.objects.exists())

    def test_service_request_cannot_be_settled_twice(self):
        arguments = {
            "service_request_id": self.request.id,
            "manager": self.manager,
            "amount": Decimal("50.00"),
            "payment_method": PaymentMethod.REQUESTING_UNIT,
        }
        settle_service_cost(**arguments)
        with self.assertRaises(ServiceCostAlreadySettledError):
            settle_service_cost(**arguments)

    def test_non_completed_request_cannot_be_settled(self):
        self.request.status = ServiceRequest.Status.IN_PROGRESS
        self.request.completed_at = None
        self.request.save(update_fields=("status", "completed_at"))
        with self.assertRaises(ServiceRequestNotCompletedError):
            settle_service_cost(
                service_request_id=self.request.id,
                manager=self.manager,
                amount=Decimal("50.00"),
                payment_method=PaymentMethod.REQUESTING_UNIT,
            )

    def test_other_building_manager_cannot_settle_request(self):
        with self.assertRaises(FinancialAccessDeniedError):
            settle_service_cost(
                service_request_id=self.request.id,
                manager=self.other_manager,
                amount=Decimal("50.00"),
                payment_method=PaymentMethod.REQUESTING_UNIT,
            )

    def test_unit_charge_methods_require_a_next_period(self):
        self.billing_period.delete()
        with self.assertRaises(NextBillingPeriodNotFoundError):
            settle_service_cost(
                service_request_id=self.request.id,
                manager=self.manager,
                amount=Decimal("50.00"),
                payment_method=PaymentMethod.REQUESTING_UNIT,
            )
        self.assertFalse(ServiceCost.objects.exists())


class BillingPeriodAndWalletTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="period-manager",
            email="period-manager@example.com",
            first_name="Period",
            last_name="Manager",
            role="manager",
        )
        self.other_manager = User.objects.create_user(
            username="unrelated-manager",
            email="unrelated-manager@example.com",
            first_name="Unrelated",
            last_name="Manager",
            role="manager",
        )
        self.building = Building.objects.create(
            name="Period Building",
            address="Main Street",
            manager=self.manager,
            total_floors=2,
            total_units=2,
        )

    def create_period(self, **overrides):
        values = {
            "building_id": self.building.id,
            "manager": self.manager,
            "label": "August 2026",
            "starts_on": date(2026, 8, 1),
            "ends_on": date(2026, 8, 31),
            "status": BillingPeriod.Status.CURRENT,
        }
        values.update(overrides)
        return create_billing_period(**values)

    def test_current_and_next_periods_can_coexist(self):
        current_period = self.create_period()
        next_period = self.create_period(
            label="September 2026",
            starts_on=date(2026, 9, 1),
            ends_on=date(2026, 9, 30),
            status=BillingPeriod.Status.NEXT,
        )
        self.assertEqual(current_period.status, BillingPeriod.Status.CURRENT)
        self.assertEqual(next_period.status, BillingPeriod.Status.NEXT)

    def test_overlapping_period_is_rejected(self):
        self.create_period()
        with self.assertRaises(BillingPeriodOverlapError):
            self.create_period(
                label="Overlapping",
                starts_on=date(2026, 8, 15),
                ends_on=date(2026, 9, 15),
                status=BillingPeriod.Status.NEXT,
            )

    def test_second_period_with_same_active_status_is_rejected(self):
        self.create_period()
        with self.assertRaises(BillingPeriodAlreadyExistsError):
            self.create_period(
                label="September 2026",
                starts_on=date(2026, 9, 1),
                ends_on=date(2026, 9, 30),
            )

    def test_invalid_date_range_is_rejected(self):
        with self.assertRaises(InvalidBillingPeriodDatesError):
            self.create_period(
                starts_on=date(2026, 8, 31),
                ends_on=date(2026, 8, 1),
            )

    def test_promoting_next_period_closes_current_period(self):
        current_period = self.create_period()
        next_period = self.create_period(
            label="September 2026",
            starts_on=date(2026, 9, 1),
            ends_on=date(2026, 9, 30),
            status=BillingPeriod.Status.NEXT,
        )
        promoted_period = promote_next_billing_period(
            building_id=self.building.id,
            manager=self.manager,
        )
        current_period.refresh_from_db()
        next_period.refresh_from_db()
        self.assertEqual(current_period.status, BillingPeriod.Status.CLOSED)
        self.assertEqual(next_period.status, BillingPeriod.Status.CURRENT)
        self.assertEqual(promoted_period, next_period)

    def test_promoting_without_next_period_is_rejected(self):
        self.create_period()
        with self.assertRaises(NextBillingPeriodNotFoundError):
            promote_next_billing_period(
                building_id=self.building.id,
                manager=self.manager,
            )

    def test_wallet_credit_updates_balance_and_audit_log(self):
        transaction_record = credit_building_wallet(
            building_id=self.building.id,
            manager=self.manager,
            amount=Decimal("150.00"),
            description="Initial funding",
        )
        wallet = BuildingWallet.objects.get(building=self.building)
        self.assertEqual(wallet.balance, Decimal("150.00"))
        self.assertEqual(transaction_record.transaction_type, "credit")
        self.assertEqual(transaction_record.balance_after, Decimal("150.00"))

    def test_non_positive_wallet_credit_is_rejected(self):
        with self.assertRaises(WalletCreditAmountError):
            credit_building_wallet(
                building_id=self.building.id,
                manager=self.manager,
                amount=Decimal("0.00"),
            )
        self.assertFalse(BuildingWallet.objects.exists())

    def test_other_manager_cannot_manage_period_or_wallet(self):
        with self.assertRaises(FinancialAccessDeniedError):
            self.create_period(manager=self.other_manager)
        with self.assertRaises(FinancialAccessDeniedError):
            credit_building_wallet(
                building_id=self.building.id,
                manager=self.other_manager,
                amount=Decimal("50.00"),
            )
