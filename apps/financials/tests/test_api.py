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
    BuildingWallet,
    PaymentMethod,
    ServiceCost,
    UnitCharge,
)
from apps.service_requests.models import ServiceRequest


class SettlementAPITests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="api-manager",
            email="api-manager@example.com",
            first_name="API",
            last_name="Manager",
            role="manager",
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.other_manager = User.objects.create_user(
            username="api-other-manager",
            email="api-other-manager@example.com",
            first_name="Other",
            last_name="Manager",
            role="manager",
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            username="api-resident",
            email="api-resident@example.com",
            first_name="API",
            last_name="Resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.worker = User.objects.create_user(
            username="api-worker",
            email="api-worker@example.com",
            first_name="API",
            last_name="Worker",
            role="service_worker",
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="API Building",
            address="Main Street",
            manager=self.manager,
            total_floors=2,
            total_units=2,
        )
        self.units = [
            Unit.objects.create(
                building=self.building,
                unit_number=str(number),
                floor_number=1,
            )
            for number in (1, 2)
        ]
        UnitResident.objects.create(
            unit=self.units[0],
            resident=self.resident,
            is_primary=True,
        )
        self.next_period = BillingPeriod.objects.create(
            building=self.building,
            label="September 2026",
            starts_on=date(2026, 9, 1),
            ends_on=date(2026, 9, 30),
            status=BillingPeriod.Status.NEXT,
        )
        self.service_request = ServiceRequest.objects.create(
            title="Elevator repair",
            description="The repair is complete.",
            resident=self.resident,
            building=self.building,
            unit=self.units[0],
            assigned_worker=self.worker,
            assigned_by=self.manager,
            assigned_at=timezone.now(),
            completed_at=timezone.now(),
            status=ServiceRequest.Status.COMPLETED,
        )
        route_arguments = {"service_request_id": self.service_request.id}
        self.preview_url = reverse(
            "financials:settlement-preview", kwargs=route_arguments
        )
        self.settlement_url = reverse(
            "financials:settlement", kwargs=route_arguments
        )

    def payload(self, payment_method=PaymentMethod.EQUAL_SPLIT):
        return {"amount": "100.00", "payment_method": payment_method}

    def test_preview_requires_manager_authentication(self):
        response = self.client.post(
            self.preview_url, self.payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(self.resident)
        response = self.client.post(
            self.preview_url, self.payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_equal_split_preview_is_read_only_and_targets_next_period(self):
        self.client.force_authenticate(self.manager)
        response = self.client.post(
            self.preview_url, self.payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            set(response.data),
            {
                "service_request_id",
                "amount",
                "payment_method",
                "billing_period_id",
                "billing_period_label",
                "allocations",
                "wallet_balance",
                "wallet_balance_after",
                "can_settle",
            },
        )
        self.assertEqual(response.data["billing_period_id"], self.next_period.id)
        self.assertEqual(
            [item["amount"] for item in response.data["allocations"]],
            [Decimal("50.00"), Decimal("50.00")],
        )
        self.assertFalse(ServiceCost.objects.exists())
        self.assertFalse(UnitCharge.objects.exists())

    def test_requesting_unit_preview_contains_only_request_unit(self):
        self.client.force_authenticate(self.manager)
        response = self.client.post(
            self.preview_url,
            self.payload(PaymentMethod.REQUESTING_UNIT),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data["allocations"]), 1)
        self.assertEqual(
            response.data["allocations"][0]["unit_id"], self.units[0].id
        )

    def test_wallet_preview_does_not_create_wallet(self):
        self.client.force_authenticate(self.manager)
        response = self.client.post(
            self.preview_url,
            self.payload(PaymentMethod.BUILDING_WALLET),
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["wallet_balance"], Decimal("0.00"))
        self.assertEqual(
            response.data["wallet_balance_after"], Decimal("-100.00")
        )
        self.assertFalse(response.data["can_settle"])
        self.assertFalse(BuildingWallet.objects.exists())

    def test_settlement_creates_next_period_unit_charges(self):
        self.client.force_authenticate(self.manager)
        response = self.client.post(
            self.settlement_url, self.payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["service_request_id"], self.service_request.id)
        self.assertEqual(UnitCharge.objects.count(), 2)
        self.assertFalse(
            UnitCharge.objects.exclude(billing_period=self.next_period).exists()
        )

    def test_duplicate_settlement_returns_conflict(self):
        self.client.force_authenticate(self.manager)
        first_response = self.client.post(
            self.settlement_url, self.payload(), format="json"
        )
        second_response = self.client.post(
            self.settlement_url, self.payload(), format="json"
        )
        self.assertEqual(first_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(second_response.status_code, status.HTTP_409_CONFLICT)

        preview_response = self.client.post(
            self.preview_url, self.payload(), format="json"
        )
        self.assertEqual(preview_response.status_code, status.HTTP_409_CONFLICT)

    def test_other_building_manager_receives_forbidden(self):
        self.client.force_authenticate(self.other_manager)
        response = self.client.post(
            self.settlement_url, self.payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_non_completed_request_returns_bad_request(self):
        self.service_request.status = ServiceRequest.Status.IN_PROGRESS
        self.service_request.completed_at = None
        self.service_request.save(update_fields=("status", "completed_at"))
        self.client.force_authenticate(self.manager)
        response = self.client.post(
            self.settlement_url, self.payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_next_period_returns_bad_request_without_writes(self):
        self.next_period.delete()
        self.client.force_authenticate(self.manager)
        response = self.client.post(
            self.settlement_url, self.payload(), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(ServiceCost.objects.exists())
        self.assertFalse(UnitCharge.objects.exists())

    def test_invalid_payload_is_rejected(self):
        self.client.force_authenticate(self.manager)
        response = self.client.post(
            self.settlement_url,
            {"amount": "0.00", "payment_method": "cash"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
