from django.contrib import admin

from apps.buildings.models import Building, Unit


class UnitInline(admin.TabularInline):
    model = Unit
    extra = 0
    fields = (
        "unit_number",
        "floor_number",
        "area_square_meters",
        "resident",
        "occupancy_status",
    )


@admin.register(Building)
class BuildingAdmin(admin.ModelAdmin):
    inlines = (UnitInline,)
    list_display = (
        "name",
        "manager",
        "total_floors",
        "total_units",
        "status",
        "updated_at",
    )
    list_filter = ("status",)
    search_fields = ("name", "address", "postal_code", "manager__username")
    autocomplete_fields = ("manager",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(Unit)
class UnitAdmin(admin.ModelAdmin):
    list_display = (
        "unit_number",
        "building",
        "floor_number",
        "resident",
        "occupancy_status",
    )
    list_filter = ("occupancy_status", "building")
    search_fields = (
        "unit_number",
        "building__name",
        "resident__username",
        "resident__email",
    )
    autocomplete_fields = ("building", "resident")
    readonly_fields = ("created_at", "updated_at")
