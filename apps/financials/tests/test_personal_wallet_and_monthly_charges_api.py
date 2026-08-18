from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.buildings.models import Building, Unit, UnitResident
from apps.financials.models import BillingPeriod, UnitCharge, UserWallet


class PersonalWalletAndMonthlyChargeAPITests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="monthly-manager",
            email="m@example.com",
            first_name="M",
            last_name="M",
            role="manager",
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="pass",
        )
        self.resident = User.objects.create_user(username="monthly-resident", email="r@example.com", first_name="R", last_name="R", role="resident", password="pass")
        self.building = Building.objects.create(name="Monthly", address="Address", manager=self.manager, total_floors=1, total_units=1)
        self.unit = Unit.objects.create(building=self.building, unit_number="1", floor_number=1)
        UnitResident.objects.create(unit=self.unit, resident=self.resident, is_primary=True)
        self.period = BillingPeriod.objects.create(building=self.building, label="Next month", starts_on=date(2026, 9, 1), ends_on=date(2026, 9, 30), status=BillingPeriod.Status.NEXT)

    def test_signup_creates_zero_personal_wallet(self):
        self.assertEqual(UserWallet.objects.get(user=self.manager).balance, Decimal("0"))
        self.assertEqual(UserWallet.objects.get(user=self.resident).balance, Decimal("0"))

    def test_resident_can_top_up_and_pay_monthly_charge_from_wallet(self):
        self.client.force_authenticate(self.manager)
        created = self.client.post(
            reverse(
                "financials:monthly-charge-create",
                kwargs={"building_name": self.building.name},
            ),
            {"amount": "75.00", "title": "Monthly maintenance"},
            format="json",
        )
        self.assertEqual(created.status_code, status.HTTP_201_CREATED)
        charge = UnitCharge.objects.get(pk=created.data[0]["id"])

        self.client.force_authenticate(self.resident)
        wallet = self.client.post(reverse("financials:personal-wallet"), {"amount": "100.00", "description": "Top-up"}, format="json")
        self.assertEqual(wallet.status_code, status.HTTP_200_OK)
        paid = self.client.post(reverse("financials:resident-charge-pay", kwargs={"charge_id": charge.id}), {"use_wallet": True}, format="json")
        self.assertEqual(paid.status_code, status.HTTP_200_OK)
        self.assertEqual(paid.data["provider"], "personal_wallet")
        self.assertEqual(UserWallet.objects.get(user=self.resident).balance, Decimal("25.00"))

    def test_manager_can_record_charge_payment_only_for_own_building(self):
        charge = UnitCharge.objects.create(unit=self.unit, billing_period=self.period, title="Monthly", amount=Decimal("25.00"), payment_method="monthly_charge")
        self.client.force_authenticate(self.manager)
        response = self.client.post(reverse("financials:manager-charge-mark-paid", kwargs={"charge_id": charge.id}), format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        charge.refresh_from_db()
        self.assertEqual(charge.status, UnitCharge.Status.PAID)

    def test_manager_cannot_create_charges_for_foreign_building_name(self):
        other = get_user_model().objects.create_user(
            username="foreign-manager",
            email="foreign@example.com",
            first_name="Foreign",
            last_name="Manager",
            role="manager",
            manager_approval_status=get_user_model().ManagerApprovalStatus.APPROVED,
            password="pass",
        )
        self.client.force_authenticate(other)
        response = self.client.post(
            reverse(
                "financials:monthly-charge-create",
                kwargs={"building_name": self.building.name},
            ),
            {"amount": "75.00", "title": "Monthly maintenance"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(UnitCharge.objects.exists())

    def test_manager_can_list_building_charges(self):
        UnitCharge.objects.create(unit=self.unit, billing_period=self.period, title="Monthly", amount=Decimal("75.00"), payment_method="monthly_charge")
        self.client.force_authenticate(self.manager)
        response = self.client.get(
            reverse("financials:manager-charge-list", kwargs={"building_id": self.building.id})
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["title"], "Monthly")
        self.assertEqual(response.data[0]["unit_number"], "1")

    def test_other_manager_cannot_list_foreign_charges(self):
        UnitCharge.objects.create(unit=self.unit, billing_period=self.period, title="Monthly", amount=Decimal("75.00"), payment_method="monthly_charge")
        other = get_user_model().objects.create_user(
            username="other-mgr",
            email="o@example.com",
            first_name="O",
            last_name="M",
            role="manager",
            manager_approval_status=get_user_model().ManagerApprovalStatus.APPROVED,
            password="pass",
        )
        self.client.force_authenticate(other)
        response = self.client.get(
            reverse("financials:manager-charge-list", kwargs={"building_id": self.building.id})
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, [])
