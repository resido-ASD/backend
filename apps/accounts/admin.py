from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.utils import timezone

from apps.accounts.models import User


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        (
            "Role and manager approval",
            {
                "fields": (
                    "role",
                    "manager_approval_status",
                    "manager_reviewed_at",
                )
            },
        ),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        (
            "Personal info",
            {
                "fields": (
                    "first_name",
                    "last_name",
                    "email",
                    "role",
                )
            },
        ),
    )
    list_display = (
        "username",
        "email",
        "first_name",
        "last_name",
        "role",
        "manager_approval_status",
        "is_staff",
        "is_active",
    )
    list_filter = (
        "role",
        "manager_approval_status",
        "is_staff",
        "is_superuser",
        "is_active",
    )
    search_fields = (
        "username",
        "email",
        "first_name",
        "last_name",
    )
    readonly_fields = UserAdmin.readonly_fields + ("manager_reviewed_at",)
    actions = (
        "approve_managers",
        "reject_managers",
        "activate_users",
        "deactivate_users",
    )

    @admin.action(description="Approve selected managers")
    def approve_managers(self, request, queryset):
        updated = queryset.filter(role=User.Role.MANAGER).update(
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            manager_reviewed_at=timezone.now(),
        )
        self.message_user(request, f"{updated} manager(s) approved.")

    @admin.action(description="Reject selected managers")
    def reject_managers(self, request, queryset):
        updated = queryset.filter(role=User.Role.MANAGER).update(
            manager_approval_status=User.ManagerApprovalStatus.REJECTED,
            manager_reviewed_at=timezone.now(),
        )
        self.message_user(request, f"{updated} manager(s) rejected.")

    @admin.action(description="Activate selected users")
    def activate_users(self, request, queryset):
        updated = queryset.update(is_active=True)
        self.message_user(request, f"{updated} user(s) activated.")

    @admin.action(description="Deactivate selected users")
    def deactivate_users(self, request, queryset):
        updated = queryset.filter(is_superuser=False).update(is_active=False)
        self.message_user(request, f"{updated} user(s) deactivated.")
