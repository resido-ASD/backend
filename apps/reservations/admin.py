from django.contrib import admin

from apps.reservations.models import Amenity, AmenitySession, Reservation


@admin.register(Amenity)
class AmenityAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "building",
        "capacity",
        "status",
        "updated_at",
    )
    list_filter = ("status", "building")
    search_fields = ("name", "description", "building__name")
    autocomplete_fields = ("building",)
    readonly_fields = ("created_at", "updated_at")


@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = (
        "session",
        "amenity",
        "user",
        "start_time",
        "end_time",
        "status",
    )
    list_filter = ("status", "amenity__building", "start_time")
    search_fields = (
        "amenity__name",
        "amenity__building__name",
        "user__username",
        "user__email",
    )
    autocomplete_fields = ("session", "amenity", "user")
    readonly_fields = ("created_at", "updated_at")


@admin.register(AmenitySession)
class AmenitySessionAdmin(admin.ModelAdmin):
    list_display = (
        "amenity",
        "start_time",
        "end_time",
        "status",
    )
    list_filter = ("status", "amenity__building", "start_time")
    search_fields = ("amenity__name", "amenity__building__name")
    autocomplete_fields = ("amenity",)
    readonly_fields = ("created_at", "updated_at")
