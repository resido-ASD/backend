from django.urls import path

from apps.announcements.api.views.manager import (
    ManagerAnnouncementCollectionAPIView,
    ManagerAnnouncementDetailAPIView,
)


app_name = "announcements"

urlpatterns = [
    path(
        "",
        ManagerAnnouncementCollectionAPIView.as_view(),
        name="manager-collection",
    ),
    path(
        "<int:announcement_id>/",
        ManagerAnnouncementDetailAPIView.as_view(),
        name="manager-detail",
    ),
]
