from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from apps.buildings.models import Building, Unit, UnitResident
from apps.financials.models import (
    BillingPeriod,
    ChargePayment,
    PaymentMethod,
    ServiceCost,
    UnitCharge,
)
from apps.service_requests.models import ServiceRequest


class ResidentFinanceAPITests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="resident-finance-manager",
            email="resident-finance-manager@example.com",
            first_name="Finance",
            last_name="Manager",
            role="manager",
        )
        self.resident = User.objects.create_user(
            username="resident-finance-user",
            email="resident-finance-user@example.com",
            first_name="Finance",
            last_name="Resident",
            role="resident",
        )
        self.other_resident = User.objects.create_user(
            username="other-finance-resident",
            email="other-finance-resident@example.com",
            first_name="Other",
            last_name="Resident",
            role="resident",
        )
        self.worker = User.objects.create_user(
            username="resident-finance-worker",
            email="resident-finance-worker@example.com",
            first_name="Finance",
            last_name="Worker",
            role="service_worker",
        )
        self.building = Building.objects.create(
            name="Resident Finance Building",
            address="Main Street",
            manager=self.manager,
            total_floors=2,
            total_units=2,
        )
        self.unit = Unit.objects.create(
            building=self.building,
            unit_number="101",
            floor_number=1,
            occupancy_status=Unit.OccupancyStatus.OCCUPIED,
        )
        self.other_unit = Unit.objects.create(
            building=self.building,
            unit_number="102",
            floor_number=1,
            occupancy_status=Unit.OccupancyStatus.OCCUPIED,
        )
        UnitResident.objects.create(
            unit=self.unit, resident=self.resident, is_primary=True
        )
        UnitResident.objects.create(
            unit=self.other_unit, resident=self.other_resident, is_primary=True
        )
        self.current_period = BillingPeriod.objects.create(
            building=self.building,
            label="August 2026",
            starts_on=date(2026, 8, 1),
            ends_on=date(2026, 8, 31),
            status=BillingPeriod.Status.CURRENT,
        )
        self.next_period = BillingPeriod.objects.create(
            building=self.building,
            label="September 2026",
            starts_on=date(2026, 9, 1),
            ends_on=date(2026, 9, 30),
            status=BillingPeriod.Status.NEXT,
        )
        self.current_charge = self.create_charge(
            unit=self.unit,
            period=self.current_period,
            title="Current repair",
            amount="200.00",
        )
        self.next_charge = self.create_charge(
            unit=self.unit,
            period=self.next_period,
            title="Next repair",
            amount="300.00",
        )
        self.other_charge = self.create_charge(
            unit=self.other_unit,
            period=self.next_period,
            title="Private other-unit repair",
            amount="900.00",
        )
        self.charge_list_url = reverse("financials:resident-charge-list")
        self.statement_url = reverse("financials:resident-statement-list")
        self.history_url = reverse("financials:resident-payment-history")

    def create_charge(self, *, unit, period, title, amount):
        request = ServiceRequest.objects.create(
            title=title,
            description="Completed work.",
            resident=(self.resident if unit == self.unit else self.other_resident),
            building=self.building,
            unit=unit,
            assigned_worker=self.worker,
            assigned_by=self.manager,
            assigned_at=timezone.now(),
            completed_at=timezone.now(),
            status=ServiceRequest.Status.COMPLETED,
        )
        cost = ServiceCost.objects.create(
            service_request=request,
            amount=Decimal(amount),
            payment_method=PaymentMethod.REQUESTING_UNIT,
            billing_period=period,
            settled_by=self.manager,
            settled_at=timezone.now(),
        )
        return UnitCharge.objects.create(
            unit=unit,
            service_cost=cost,
            billing_period=period,
            title=title,
            amount=Decimal(amount),
            payment_method=PaymentMethod.REQUESTING_UNIT,
        )

    def test_charge_list_requires_resident(self):
        response = self.client.get(self.charge_list_url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.client.force_authenticate(self.manager)
        response = self.client.get(self.charge_list_url)
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_charge_list_contains_only_active_resident_units(self):
        self.client.force_authenticate(self.resident)
        response = self.client.get(self.charge_list_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual({item["id"] for item in response.data}, {
            self.current_charge.id, self.next_charge.id
        })
        self.assertEqual(response.data[0]["service_request_id"], self.next_charge.service_request_id)
        self.assertIn("period_label", response.data[0])

    def test_charge_list_filters_period_and_orders_amount(self):
        self.client.force_authenticate(self.resident)
        response = self.client.get(
            self.charge_list_url,
            {"period_status": "next", "ordering": "amount"},
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual([item["id"] for item in response.data], [self.next_charge.id])

    def test_statement_contains_current_and_next_charges(self):
        self.client.force_authenticate(self.resident)
        response = self.client.get(self.statement_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 2)

    def test_resident_can_pay_owned_charge_and_payment_is_audited(self):
        self.client.force_authenticate(self.resident)
        url = reverse(
            "financials:resident-charge-pay",
            kwargs={"charge_id": self.next_charge.id},
        )
        response = self.client.post(url, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["provider"], "mock_gateway")
        self.assertEqual(response.data["amount"], Decimal("300.00"))
        self.next_charge.refresh_from_db()
        self.assertEqual(self.next_charge.status, UnitCharge.Status.PAID)
        self.assertIsNotNone(self.next_charge.paid_at)
        self.assertTrue(ChargePayment.objects.filter(charge=self.next_charge).exists())

        duplicate = self.client.post(url, format="json")
        self.assertEqual(duplicate.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(ChargePayment.objects.filter(charge=self.next_charge).count(), 1)

    def test_resident_cannot_pay_another_units_charge(self):
        self.client.force_authenticate(self.resident)
        response = self.client.post(
            reverse(
                "financials:resident-charge-pay",
                kwargs={"charge_id": self.other_charge.id},
            ),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_unknown_charge_returns_not_found(self):
        self.client.force_authenticate(self.resident)
        response = self.client.post(
            reverse("financials:resident-charge-pay", kwargs={"charge_id": 999999}),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_payment_history_is_paginated_and_contains_owned_payments(self):
        self.client.force_authenticate(self.resident)
        self.client.post(
            reverse(
                "financials:resident-charge-pay",
                kwargs={"charge_id": self.current_charge.id},
            ),
            format="json",
        )
        response = self.client.get(self.history_url, {"page_size": 1})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(len(response.data["results"]), 1)
        self.assertEqual(response.data["results"][0]["charge"]["id"], self.current_charge.id)
