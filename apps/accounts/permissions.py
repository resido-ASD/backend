from rest_framework.permissions import BasePermission


class BaseRolePermission(BasePermission):
    allowed_roles: frozenset[str] = frozenset()
    message = "You do not have permission to perform this action."

    def has_permission(self, request, view) -> bool:
        user = request.user

        return bool(
            user
            and user.is_authenticated
            and getattr(user, "role", None) in self.allowed_roles
        )


class IsResident(BaseRolePermission):
    allowed_roles = frozenset({"resident"})


class IsManager(BaseRolePermission):
    allowed_roles = frozenset({"manager"})

    def has_permission(self, request, view) -> bool:
        return bool(
            super().has_permission(request, view)
            and request.user.is_approved_manager
        )


class IsServiceWorker(BaseRolePermission):
    allowed_roles = frozenset({"service_worker"})


class IsResidentOrManager(BaseRolePermission):
    allowed_roles = frozenset({
        "resident",
        "manager",
    })

    def has_permission(self, request, view) -> bool:
        if not super().has_permission(request, view):
            return False

        return bool(
            request.user.role != "manager"
            or request.user.is_approved_manager
        )


class IsManagerOrServiceWorker(BaseRolePermission):
    allowed_roles = frozenset({
        "manager",
        "service_worker",
    })

    def has_permission(self, request, view) -> bool:
        if not super().has_permission(request, view):
            return False

        return bool(
            request.user.role != "manager"
            or request.user.is_approved_manager
        )
