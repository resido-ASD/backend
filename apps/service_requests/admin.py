from django.contrib import admin

from apps.service_requests.models import ServiceRequest


@admin.register(ServiceRequest)
class ServiceRequestAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "building",
        "unit",
        "resident",
        "assigned_worker",
        "status",
        "created_at",
    )
    list_filter = ("status", "building", "created_at")
    search_fields = (
        "title",
        "description",
        "resident__username",
        "assigned_worker__username",
        "building__name",
        "unit__unit_number",
    )
    autocomplete_fields = (
        "resident",
        "building",
        "unit",
        "assigned_worker",
        "assigned_by",
    )
    readonly_fields = ("created_at", "updated_at")
