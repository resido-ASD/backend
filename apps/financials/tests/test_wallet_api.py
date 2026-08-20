from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.buildings.models import Building, Unit, UnitResident
from apps.financials.models import BuildingWallet


class BuildingWalletAPITests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="wallet-manager",
            email="wallet-manager@example.com",
            first_name="Wallet",
            last_name="Manager",
            role="manager",
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.other_manager = User.objects.create_user(
            username="wallet-other-manager",
            email="wallet-other-manager@example.com",
            first_name="Other",
            last_name="Manager",
            role="manager",
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            username="wallet-resident",
            email="wallet-resident@example.com",
            first_name="Wallet",
            last_name="Resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.worker = User.objects.create_user(
            username="wallet-worker",
            email="wallet-worker@example.com",
            first_name="Wallet",
            last_name="Worker",
            role="service_worker",
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Wallet Building",
            address="Wallet Street",
            manager=self.manager,
            total_floors=2,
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
        BuildingWallet.objects.create(
            building=self.building,
            balance=Decimal("5000000.00"),
        )

    def wallet_url(self):
        return reverse("financials:building-wallet-list")

    def test_manager_can_view_managed_building_wallet(self):
        self.client.force_authenticate(user=self.manager)
        response = self.client.get(self.wallet_url())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["building_id"], self.building.id)
        self.assertEqual(response.data[0]["balance"], Decimal("5000000.00"))

    def test_manager_sees_zero_when_wallet_not_created(self):
        other_building = Building.objects.create(
            name="Empty Wallet Building",
            address="Second Street",
            manager=self.manager,
            total_floors=2,
            total_units=1,
        )
        self.client.force_authenticate(user=self.manager)
        response = self.client.get(self.wallet_url())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        balances = {item["building_id"]: item["balance"] for item in response.data}
        self.assertEqual(balances[self.building.id], Decimal("5000000.00"))
        self.assertEqual(balances[other_building.id], Decimal("0.00"))

    def test_resident_can_view_building_wallet(self):
        self.client.force_authenticate(user=self.resident)
        response = self.client.get(self.wallet_url())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["building_name"], "Wallet Building")
        self.assertEqual(response.data[0]["balance"], Decimal("5000000.00"))

    def test_other_manager_does_not_see_foreign_wallet(self):
        self.client.force_authenticate(user=self.other_manager)
        response = self.client.get(self.wallet_url())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])

    def test_worker_cannot_view_wallet(self):
        self.client.force_authenticate(user=self.worker)
        response = self.client.get(self.wallet_url())
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def credit_url(self):
        return reverse(
            "financials:building-wallet-credit",
            kwargs={"building_id": self.building.id},
        )

    def test_manager_can_credit_building_wallet(self):
        self.client.force_authenticate(user=self.manager)
        response = self.client.post(
            self.credit_url(),
            {"amount": "1000000.00", "description": "Initial funding"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["building_id"], self.building.id)
        self.assertEqual(response.data["balance"], Decimal("6000000.00"))

    def test_other_manager_cannot_credit_foreign_wallet(self):
        self.client.force_authenticate(user=self.other_manager)
        response = self.client.post(
            self.credit_url(),
            {"amount": "100.00"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_resident_cannot_credit_building_wallet(self):
        self.client.force_authenticate(user=self.resident)
        response = self.client.post(
            self.credit_url(),
            {"amount": "100.00"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
