from datetime import date

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class FinancialMigrationTests(TransactionTestCase):
    migrate_from = ("financials", "0001_initial")
    migrate_to = ("financials", "0003_chargepayment_and_more")

    def setUp(self):
        super().setUp()
        executor = MigrationExecutor(connection)
        executor.migrate([self.migrate_from])
        old_apps = executor.loader.project_state([self.migrate_from]).apps

        User = old_apps.get_model("accounts", "User")
        Building = old_apps.get_model("buildings", "Building")
        BillingPeriod = old_apps.get_model("financials", "BillingPeriod")

        manager = User.objects.create(
            username="legacy-manager",
            email="legacy-manager@example.com",
            first_name="Legacy",
            last_name="Manager",
            role="manager",
            password="!",
        )
        building = Building.objects.create(
            name="Legacy Building",
            address="Legacy Address",
            manager_id=manager.id,
            total_floors=1,
            total_units=1,
        )
        BillingPeriod.objects.create(
            building_id=building.id,
            label="Legacy Open Period",
            starts_on=date(2026, 8, 1),
            ends_on=date(2026, 8, 31),
            status="open",
        )

        executor = MigrationExecutor(connection)
        executor.migrate([self.migrate_to])
        self.apps = executor.loader.project_state([self.migrate_to]).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_existing_open_period_is_preserved_as_next(self):
        BillingPeriod = self.apps.get_model("financials", "BillingPeriod")
        period = BillingPeriod.objects.get(label="Legacy Open Period")
        self.assertEqual(period.status, "next")

    def test_latest_payment_table_is_available_after_upgrade(self):
        ChargePayment = self.apps.get_model("financials", "ChargePayment")
        self.assertEqual(ChargePayment._meta.db_table, "financials_chargepayment")
