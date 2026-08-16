from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class ManagerApprovalMigrationTests(TransactionTestCase):
    migrate_from = ("accounts", "0001_initial")
    migrate_to = (
        "accounts",
        "0002_user_manager_approval_status_and_more",
    )

    def setUp(self):
        super().setUp()
        executor = MigrationExecutor(connection)
        executor.migrate([self.migrate_from])
        old_apps = executor.loader.project_state([self.migrate_from]).apps
        User = old_apps.get_model("accounts", "User")

        self.manager_id = User.objects.create(
            username="legacy_manager",
            email="legacy-manager@example.com",
            first_name="Legacy",
            last_name="Manager",
            role="manager",
            password="!",
        ).pk
        self.resident_id = User.objects.create(
            username="legacy_resident",
            email="legacy-resident@example.com",
            first_name="Legacy",
            last_name="Resident",
            role="resident",
            password="!",
        ).pk

        executor = MigrationExecutor(connection)
        executor.migrate([self.migrate_to])
        self.apps = executor.loader.project_state([self.migrate_to]).apps

    def tearDown(self):
        executor = MigrationExecutor(connection)
        executor.migrate(executor.loader.graph.leaf_nodes())
        super().tearDown()

    def test_existing_manager_is_backfilled_as_approved(self):
        User = self.apps.get_model("accounts", "User")
        manager = User.objects.get(pk=self.manager_id)

        self.assertEqual(manager.manager_approval_status, "approved")
        self.assertIsNotNone(manager.manager_reviewed_at)

    def test_existing_non_manager_has_no_approval_state(self):
        User = self.apps.get_model("accounts", "User")
        resident = User.objects.get(pk=self.resident_id)

        self.assertIsNone(resident.manager_approval_status)
        self.assertIsNone(resident.manager_reviewed_at)
