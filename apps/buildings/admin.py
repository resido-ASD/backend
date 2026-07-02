from django.contrib import admin

from apps.buildings.models import Building, Unit, UnitResident


class UnitInline(admin.TabularInline):
    model = Unit
    extra = 0
    fields = (
        "unit_number",
        "floor_number",
        "area_square_meters",
        "occupancy_status",
    )


class UnitResidentInline(admin.TabularInline):
    model = UnitResident
    extra = 0
    fields = (
        "resident",
        "is_primary",
        "moved_in_at",
        "moved_out_at",
    )
    autocomplete_fields = ("resident",)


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
    inlines = (UnitResidentInline,)
    list_display = (
        "unit_number",
        "building",
        "floor_number",
        "occupancy_status",
    )
    list_filter = ("occupancy_status", "building")
    search_fields = (
        "unit_number",
        "building__name",
        "residents__username",
        "residents__email",
    )
    autocomplete_fields = ("building",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(UnitResident)
class UnitResidentAdmin(admin.ModelAdmin):
    list_display = (
        "resident",
        "unit",
        "is_primary",
        "moved_in_at",
        "moved_out_at",
    )
    list_filter = ("is_primary", "unit__building")
    search_fields = (
        "resident__username",
        "resident__email",
        "unit__unit_number",
        "unit__building__name",
    )
    autocomplete_fields = ("unit", "resident")
    readonly_fields = ("created_at", "updated_at")
