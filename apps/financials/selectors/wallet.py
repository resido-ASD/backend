from decimal import Decimal

from apps.buildings.models import Building
from apps.financials.models import BuildingWallet


def list_wallet_balances_for_user(*, user):
    """Return read-only wallet summaries visible to the authenticated user."""
    if user.role == "manager":
        buildings = Building.objects.filter(manager=user).order_by("id")
    elif user.role == "resident":
        building_ids = (
            user.unit_residencies.filter(moved_out_at__isnull=True)
            .values_list("unit__building_id", flat=True)
            .distinct()
        )
        buildings = Building.objects.filter(pk__in=building_ids).order_by("id")
    else:
        return []

    wallets_by_building = {
        wallet.building_id: wallet.balance
        for wallet in BuildingWallet.objects.filter(
            building__in=buildings,
        )
    }

    return [
        {
            "building_id": building.id,
            "building_name": building.name,
            "balance": wallets_by_building.get(building.id, Decimal("0.00")),
        }
        for building in buildings
    ]
