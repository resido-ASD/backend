from types import SimpleNamespace

from django.contrib import admin
from django.contrib.admin.models import CHANGE, LogEntry
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.accounts.admin import CustomUserAdmin
from apps.accounts.permissions import (
    IsManager,
    IsManagerOrServiceWorker,
    IsResidentOrManager,
)


class ManagerApprovalModelTests(TestCase):
    def setUp(self):
        self.User = get_user_model()

    def create_user(self, *, username, role):
        return self.User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            first_name="Test",
            last_name="User",
            role=role,
            password="S3cure!Pass2026",
        )

    def test_new_manager_starts_pending(self):
        manager = self.create_user(username="manager", role=self.User.Role.MANAGER)

        self.assertEqual(
            manager.manager_approval_status,
            self.User.ManagerApprovalStatus.PENDING,
        )
        self.assertIsNone(manager.manager_reviewed_at)

    def test_resident_and_worker_have_no_approval_status(self):
        resident = self.create_user(username="resident", role=self.User.Role.RESIDENT)
        worker = self.create_user(
            username="worker",
            role=self.User.Role.SERVICE_WORKER,
        )

        self.assertIsNone(resident.manager_approval_status)
        self.assertIsNone(worker.manager_approval_status)

    def test_approving_and_returning_to_pending_manage_review_time(self):
        manager = self.create_user(username="manager", role=self.User.Role.MANAGER)

        manager.manager_approval_status = self.User.ManagerApprovalStatus.APPROVED
        manager.save()
        self.assertIsNotNone(manager.manager_reviewed_at)

        manager.manager_approval_status = self.User.ManagerApprovalStatus.PENDING
        manager.save()
        self.assertIsNone(manager.manager_reviewed_at)

    def test_non_manager_cannot_keep_manager_approval_data(self):
        manager = self.create_user(username="manager", role=self.User.Role.MANAGER)
        manager.manager_approval_status = self.User.ManagerApprovalStatus.REJECTED
        manager.manager_reviewed_at = timezone.now()
        manager.role = self.User.Role.RESIDENT
        manager.save()

        self.assertIsNone(manager.manager_approval_status)
        self.assertIsNone(manager.manager_reviewed_at)


class ManagerApprovalPermissionTests(TestCase):
    def setUp(self):
        self.User = get_user_model()

    @staticmethod
    def has_permission(permission_class, user):
        request = SimpleNamespace(user=user)
        return permission_class().has_permission(request, None)

    def test_only_approved_manager_passes_manager_permission(self):
        pending = self.User.objects.create_user(
            username="pending",
            email="pending@example.com",
            first_name="Pending",
            last_name="Manager",
            role=self.User.Role.MANAGER,
            password="S3cure!Pass2026",
        )
        approved = self.User.objects.create_user(
            username="approved",
            email="approved@example.com",
            first_name="Approved",
            last_name="Manager",
            role=self.User.Role.MANAGER,
            manager_approval_status=self.User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )

        rejected = self.User.objects.create_user(
            username="rejected",
            email="rejected@example.com",
            first_name="Rejected",
            last_name="Manager",
            role=self.User.Role.MANAGER,
            manager_approval_status=self.User.ManagerApprovalStatus.REJECTED,
            password="S3cure!Pass2026",
        )

        self.assertFalse(self.has_permission(IsManager, pending))
        self.assertFalse(self.has_permission(IsManager, rejected))
        self.assertTrue(self.has_permission(IsManager, approved))

    def test_combined_permissions_also_reject_unapproved_managers(self):
        manager = self.User.objects.create_user(
            username="pending",
            email="pending@example.com",
            first_name="Pending",
            last_name="Manager",
            role=self.User.Role.MANAGER,
            password="S3cure!Pass2026",
        )

        self.assertFalse(self.has_permission(IsResidentOrManager, manager))
        self.assertFalse(self.has_permission(IsManagerOrServiceWorker, manager))


class ManagerApprovalAuthenticationTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    @staticmethod
    def create_user(*, username, role="resident", is_active=True):
        User = get_user_model()
        return User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            first_name="Auth",
            last_name="User",
            role=role,
            is_active=is_active,
            password="S3cure!Pass2026",
        )

    def test_registered_manager_can_login_and_see_pending_status(self):
        registration_response = self.client.post(
            reverse("accounts:register"),
            {
                "username": "new_manager",
                "email": "new-manager@example.com",
                "first_name": "New",
                "last_name": "Manager",
                "role": "manager",
                "password": "S3cure!Pass2026",
                "password_confirm": "S3cure!Pass2026",
            },
            format="json",
        )
        login_response = self.client.post(
            reverse("accounts:login"),
            {
                "username": "new_manager",
                "password": "S3cure!Pass2026",
            },
            format="json",
        )

        self.assertEqual(
            registration_response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(
            registration_response.data["manager_approval_status"],
            "pending",
        )
        self.assertEqual(login_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            login_response.data["user"]["manager_approval_status"],
            "pending",
        )

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login_response.data['access']}",
        )
        me_response = self.client.get(reverse("accounts:me"))

        self.assertEqual(me_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            me_response.data["manager_approval_status"],
            "pending",
        )

    def test_rejected_manager_can_login_and_see_rejected_status(self):
        User = get_user_model()
        manager = self.create_user(
            username="rejected_manager",
            role=User.Role.MANAGER,
        )
        manager.manager_approval_status = User.ManagerApprovalStatus.REJECTED
        manager.save()

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": manager.username,
                "password": "S3cure!Pass2026",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data["user"]["manager_approval_status"],
            "rejected",
        )

    def test_pending_and_rejected_managers_cannot_list_workers(self):
        User = get_user_model()
        pending = self.create_user(
            username="pending_manager",
            role=User.Role.MANAGER,
        )
        rejected = self.create_user(
            username="rejected_manager_for_workers",
            role=User.Role.MANAGER,
        )
        rejected.manager_approval_status = (
            User.ManagerApprovalStatus.REJECTED
        )
        rejected.save()

        for manager in (pending, rejected):
            self.client.force_authenticate(user=manager)
            response = self.client.get(reverse("accounts:workers"))
            self.assertEqual(
                response.status_code,
                status.HTTP_403_FORBIDDEN,
            )

    def test_approved_manager_can_list_workers(self):
        User = get_user_model()
        manager = self.create_user(
            username="approved_manager",
            role=User.Role.MANAGER,
        )
        manager.manager_approval_status = User.ManagerApprovalStatus.APPROVED
        manager.save()
        self.create_user(
            username="available_worker",
            role=User.Role.SERVICE_WORKER,
        )
        self.client.force_authenticate(user=manager)

        response = self.client.get(reverse("accounts:workers"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["username"], "available_worker")

    def test_inactive_user_cannot_login(self):
        user = self.create_user(username="inactive", is_active=False)

        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": user.username,
                "password": "S3cure!Pass2026",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_inactive_user_cannot_refresh_or_use_existing_access_token(self):
        user = self.create_user(username="deactivated_later")
        login_response = self.client.post(
            reverse("accounts:login"),
            {
                "username": user.username,
                "password": "S3cure!Pass2026",
            },
            format="json",
        )
        access_token = login_response.data["access"]
        refresh_token = login_response.data["refresh"]
        user.is_active = False
        user.save(update_fields=("is_active",))

        refresh_response = self.client.post(
            reverse("accounts:token-refresh"),
            {"refresh": refresh_token},
            format="json",
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {access_token}",
        )
        me_response = self.client.get(reverse("accounts:me"))

        self.assertEqual(
            refresh_response.status_code,
            status.HTTP_403_FORBIDDEN,
        )
        self.assertEqual(
            refresh_response.data["detail"],
            "This account is inactive.",
        )
        self.assertEqual(
            me_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )


class ManagerApprovalAdminTests(TestCase):
    def setUp(self):
        self.User = get_user_model()
        self.site = admin.AdminSite()
        self.model_admin = CustomUserAdmin(self.User, self.site)
        self.request = RequestFactory().post("/admin/accounts/user/")
        self.request.user = self.User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            first_name="System",
            last_name="Admin",
            role=self.User.Role.SERVICE_WORKER,
            password="S3cure!Pass2026",
        )
        self.request._messages = _MessageCollector()

    def test_admin_can_approve_manager(self):
        manager = self.User.objects.create_user(
            username="manager",
            email="manager@example.com",
            first_name="Building",
            last_name="Manager",
            role=self.User.Role.MANAGER,
            password="S3cure!Pass2026",
        )

        self.model_admin.approve_managers(
            self.request,
            self.User.objects.filter(pk=manager.pk),
        )
        manager.refresh_from_db()

        self.assertEqual(
            manager.manager_approval_status,
            self.User.ManagerApprovalStatus.APPROVED,
        )
        self.assertIsNotNone(manager.manager_reviewed_at)
        self.assertTrue(
            LogEntry.objects.filter(
                user=self.request.user,
                object_id=str(manager.pk),
                action_flag=CHANGE,
                change_message="Manager approved through admin action.",
            ).exists()
        )

    def test_admin_action_does_not_approve_non_manager(self):
        resident = self.User.objects.create_user(
            username="resident",
            email="resident@example.com",
            first_name="Building",
            last_name="Resident",
            role=self.User.Role.RESIDENT,
            password="S3cure!Pass2026",
        )

        self.model_admin.approve_managers(
            self.request,
            self.User.objects.filter(pk=resident.pk),
        )
        resident.refresh_from_db()

        self.assertIsNone(resident.manager_approval_status)
        self.assertFalse(
            LogEntry.objects.filter(object_id=str(resident.pk)).exists()
        )

    def test_admin_can_reject_manager(self):
        manager = self.User.objects.create_user(
            username="rejected_manager",
            email="rejected-manager@example.com",
            first_name="Rejected",
            last_name="Manager",
            role=self.User.Role.MANAGER,
            password="S3cure!Pass2026",
        )

        self.model_admin.reject_managers(
            self.request,
            self.User.objects.filter(pk=manager.pk),
        )
        manager.refresh_from_db()

        self.assertEqual(
            manager.manager_approval_status,
            self.User.ManagerApprovalStatus.REJECTED,
        )
        self.assertIsNotNone(manager.manager_reviewed_at)
        self.assertTrue(
            LogEntry.objects.filter(
                object_id=str(manager.pk),
                change_message="Manager rejected through admin action.",
            ).exists()
        )

    def test_admin_can_deactivate_regular_user_but_not_superuser(self):
        resident = self.User.objects.create_user(
            username="suspicious_resident",
            email="suspicious-resident@example.com",
            first_name="Suspicious",
            last_name="Resident",
            role=self.User.Role.RESIDENT,
            password="S3cure!Pass2026",
        )

        self.model_admin.deactivate_users(
            self.request,
            self.User.objects.filter(pk__in=(resident.pk, self.request.user.pk)),
        )
        resident.refresh_from_db()
        self.request.user.refresh_from_db()

        self.assertFalse(resident.is_active)
        self.assertTrue(self.request.user.is_active)
        self.assertTrue(
            LogEntry.objects.filter(
                object_id=str(resident.pk),
                change_message="User deactivated through admin action.",
            ).exists()
        )
        self.assertFalse(
            LogEntry.objects.filter(
                object_id=str(self.request.user.pk),
                change_message="User deactivated through admin action.",
            ).exists()
        )

    def test_admin_can_reactivate_user_and_logs_the_action(self):
        resident = self.User.objects.create_user(
            username="inactive_resident",
            email="inactive-resident@example.com",
            first_name="Inactive",
            last_name="Resident",
            role=self.User.Role.RESIDENT,
            is_active=False,
            password="S3cure!Pass2026",
        )

        self.model_admin.activate_users(
            self.request,
            self.User.objects.filter(pk=resident.pk),
        )
        resident.refresh_from_db()

        self.assertTrue(resident.is_active)
        self.assertTrue(
            LogEntry.objects.filter(
                object_id=str(resident.pk),
                change_message="User activated through admin action.",
            ).exists()
        )


class _MessageCollector:
    def add(self, level, message, extra_tags=""):
        pass
