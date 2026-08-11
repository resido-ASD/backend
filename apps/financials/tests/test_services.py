from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.buildings.models import Building, Unit, UnitResident
from apps.financials.exceptions import (
    FinancialAccessDeniedError,
    InsufficientWalletBalanceError,
    RequestingUnitRequiredError,
    ServiceCostAlreadySettledError,
    ServiceRequestNotCompletedError,
)
from apps.financials.models import (
    BillingPeriod,
    BuildingWallet,
    PaymentMethod,
    ServiceCost,
    UnitCharge,
    WalletTransaction,
)
from apps.financials.services import allocate_equally, settle_service_cost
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
