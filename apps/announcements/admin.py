from django.contrib import admin

from apps.announcements.models import Announcement, AnnouncementRead


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "building",
        "author",
        "status",
        "published_at",
        "updated_at",
    )
    list_filter = ("status", "building", "published_at")
    search_fields = (
        "title",
        "content",
        "building__name",
        "author__username",
        "author__email",
    )
    autocomplete_fields = ("building", "author")
    readonly_fields = ("created_at", "updated_at")


@admin.register(AnnouncementRead)
class AnnouncementReadAdmin(admin.ModelAdmin):
    list_display = ("announcement", "resident", "read_at")
    list_filter = ("announcement__building", "read_at")
    search_fields = (
        "announcement__title",
        "resident__username",
        "resident__email",
    )
    autocomplete_fields = ("announcement", "resident")
    readonly_fields = ("read_at",)
