from django.contrib import admin

from apps.service_requests.models import ServiceRequest, WorkReport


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


@admin.register(WorkReport)
class WorkReportAdmin(admin.ModelAdmin):
    list_display = (
        "service_request",
        "worker",
        "amount",
        "submitted_at",
    )
    list_filter = ("submitted_at",)
    search_fields = (
        "service_request__title",
        "worker__username",
        "description",
    )
    readonly_fields = ("created_at",)
