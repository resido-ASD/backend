from django.contrib.auth import get_user_model
from django.db.models import Q, QuerySet

from apps.buildings.models import Building, UnitResident


def list_contacts(*, user) -> QuerySet:
    User = get_user_model()
    active_users = User.objects.filter(is_active=True).exclude(pk=user.pk)

    if user.role == User.Role.MANAGER:
        managed_building_ids = Building.objects.filter(
            manager=user,
            status=Building.Status.ACTIVE,
        ).values_list("id", flat=True)

        contact_filter = (
            Q(
                role=User.Role.RESIDENT,
                unit_residencies__unit__building_id__in=managed_building_ids,
                unit_residencies__moved_out_at__isnull=True,
            )
            | Q(role=User.Role.SERVICE_WORKER)
        )
        return (
            active_users
            .filter(contact_filter)
            .distinct()
            .order_by("first_name", "last_name", "username")
        )

    if user.role == User.Role.RESIDENT:
        resident_building_ids = UnitResident.objects.filter(
            resident=user,
            moved_out_at__isnull=True,
            unit__building__status=Building.Status.ACTIVE,
        ).values_list("unit__building_id", flat=True)

        contact_filter = Q(
            role=User.Role.RESIDENT,
            unit_residencies__unit__building_id__in=resident_building_ids,
            unit_residencies__moved_out_at__isnull=True,
        ) | Q(
            role=User.Role.MANAGER,
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            managed_buildings__id__in=resident_building_ids,
            managed_buildings__status=Building.Status.ACTIVE,
        )
        return (
            active_users
            .filter(contact_filter)
            .distinct()
            .order_by("first_name", "last_name", "username")
        )

    if user.role == User.Role.SERVICE_WORKER:
        return (
            active_users.filter(
                role=User.Role.MANAGER,
                manager_approval_status=User.ManagerApprovalStatus.APPROVED,
                managed_buildings__status=Building.Status.ACTIVE,
            )
            .distinct()
            .order_by("first_name", "last_name", "username")
        )

    return active_users.none()
