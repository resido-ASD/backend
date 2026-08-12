from concurrent.futures import ThreadPoolExecutor
from datetime import date
from decimal import Decimal
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import connection, connections
from django.test import TransactionTestCase
from django.utils import timezone

from apps.buildings.models import Building, Unit, UnitResident
from apps.financials.exceptions import (
    InsufficientWalletBalanceError,
    ServiceCostAlreadySettledError,
)
from apps.financials.models import (
    BillingPeriod,
    BuildingWallet,
    PaymentMethod,
    ServiceCost,
    UnitCharge,
    WalletTransaction,
)
from apps.financials.services import settle_service_cost
from apps.service_requests.models import ServiceRequest


@skipUnless(connection.vendor == "postgresql", "PostgreSQL locking test")
class FinancialConcurrencyTests(TransactionTestCase):
    reset_sequences = True

    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="concurrency-manager",
            email="concurrency-manager@example.com",
            first_name="Concurrency",
            last_name="Manager",
            role="manager",
        )
        self.resident = User.objects.create_user(
            username="concurrency-resident",
            email="concurrency-resident@example.com",
            first_name="Concurrency",
            last_name="Resident",
            role="resident",
        )
        self.worker = User.objects.create_user(
            username="concurrency-worker",
            email="concurrency-worker@example.com",
            first_name="Concurrency",
            last_name="Worker",
            role="service_worker",
        )
        self.building = Building.objects.create(
            name="Concurrency Building",
            address="Main Street",
            manager=self.manager,
            total_floors=1,
            total_units=1,
        )
        self.unit = Unit.objects.create(
            building=self.building,
            unit_number="101",
            floor_number=1,
        )
        UnitResident.objects.create(
            unit=self.unit,
            resident=self.resident,
            is_primary=True,
        )
        BillingPeriod.objects.create(
            building=self.building,
            label="Next Period",
            starts_on=date(2026, 9, 1),
            ends_on=date(2026, 9, 30),
            status=BillingPeriod.Status.NEXT,
        )

    def create_completed_request(self, title):
        return ServiceRequest.objects.create(
            title=title,
            description="Completed work.",
            resident=self.resident,
            building=self.building,
            unit=self.unit,
            assigned_worker=self.worker,
            assigned_by=self.manager,
            assigned_at=timezone.now(),
            completed_at=timezone.now(),
            status=ServiceRequest.Status.COMPLETED,
        )

    def run_concurrently(self, calls):
        barrier = Barrier(len(calls))

        def execute(call):
            connections.close_all()
            barrier.wait()
            try:
                call()
                return "success"
            except (ServiceCostAlreadySettledError, InsufficientWalletBalanceError) as error:
                return type(error).__name__
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=len(calls)) as executor:
            return list(executor.map(execute, calls))

    def test_same_request_cannot_be_settled_concurrently_twice(self):
        service_request = self.create_completed_request("Concurrent settlement")

        def settle():
            manager = get_user_model().objects.get(pk=self.manager.pk)
            settle_service_cost(
                service_request_id=service_request.pk,
                manager=manager,
                amount=Decimal("100.00"),
                payment_method=PaymentMethod.REQUESTING_UNIT,
            )

        results = self.run_concurrently([settle, settle])
        self.assertCountEqual(
            results,
            ["success", "ServiceCostAlreadySettledError"],
        )
        self.assertEqual(ServiceCost.objects.count(), 1)
        self.assertEqual(UnitCharge.objects.count(), 1)

    def test_concurrent_wallet_debits_cannot_overdraw_balance(self):
        first_request = self.create_completed_request("First wallet debit")
        second_request = self.create_completed_request("Second wallet debit")
        wallet = BuildingWallet.objects.create(
            building=self.building,
            balance=Decimal("100.00"),
        )

        def settle(request_id):
            def call():
                manager = get_user_model().objects.get(pk=self.manager.pk)
                settle_service_cost(
                    service_request_id=request_id,
                    manager=manager,
                    amount=Decimal("80.00"),
                    payment_method=PaymentMethod.BUILDING_WALLET,
                )
            return call

        results = self.run_concurrently([
            settle(first_request.pk),
            settle(second_request.pk),
        ])
        self.assertCountEqual(
            results,
            ["success", "InsufficientWalletBalanceError"],
        )
        wallet.refresh_from_db()
        self.assertEqual(wallet.balance, Decimal("20.00"))
        self.assertEqual(ServiceCost.objects.count(), 1)
        self.assertEqual(WalletTransaction.objects.count(), 1)
