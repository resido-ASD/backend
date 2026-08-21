from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from apps.buildings.models import Building
from apps.financials.models import BillingPeriod, ServiceCost
from apps.service_requests.api.serializers.listing import ServiceRequestListSerializer
from apps.service_requests.models import ServiceRequest


class ServiceRequestListSerializerTests(TestCase):
    def setUp(self):
        self.User = get_user_model()
        self.resident = self.User.objects.create_user(
            first_name="Unit",
            last_name="Resident",
            email="resident@example.com",
            username="resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.manager = self.User.objects.create_user(
            first_name="Building",
            last_name="Manager",
            email="manager@example.com",
            username="manager",
            role="manager",
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Sunrise Complex",
            address="Main Street",
            manager=self.manager,
            total_floors=5,
            total_units=20,
        )
        self.request = ServiceRequest.objects.create(
            title="Water leak",
            description="Kitchen pipe is leaking.",
            resident=self.resident,
            building=self.building,
        )

    def serialize(self):
        return ServiceRequestListSerializer(
            instance=ServiceRequest.objects.get(pk=self.request.pk)
        ).data

    def test_payment_method_is_none_without_settlement(self):
        self.assertIsNone(self.serialize()["payment_method"])

    def test_payment_method_comes_from_service_cost(self):
        period = BillingPeriod.objects.create(
            building=self.building,
            starts_on=timezone.now().date(),
            ends_on=timezone.now().date(),
        )
        ServiceCost.objects.create(
            service_request=self.request,
            amount=Decimal("100.00"),
            payment_method="split_equally",
            settled_by=self.manager,
            settled_at=timezone.now(),
            billing_period=period,
        )

        self.assertEqual(self.serialize()["payment_method"], "split_equally")
