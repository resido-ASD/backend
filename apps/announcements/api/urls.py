from django.urls import path

from apps.announcements.api.views.manager import (
    ManagerAnnouncementCollectionAPIView,
    ManagerAnnouncementDetailAPIView,
)
from apps.announcements.api.views.resident import (
    MarkAnnouncementReadAPIView,
    ResidentAnnouncementDetailAPIView,
    ResidentAnnouncementFeedAPIView,
    ResidentUnreadAnnouncementCountAPIView,
)


app_name = "announcements"

urlpatterns = [
    path(
        "feed/",
        ResidentAnnouncementFeedAPIView.as_view(),
        name="resident-feed",
    ),
    path(
        "feed/unread-count/",
        ResidentUnreadAnnouncementCountAPIView.as_view(),
        name="resident-unread-count",
    ),
    path(
        "feed/<int:announcement_id>/",
        ResidentAnnouncementDetailAPIView.as_view(),
        name="resident-detail",
    ),
    path(
        "feed/<int:announcement_id>/read/",
        MarkAnnouncementReadAPIView.as_view(),
        name="resident-mark-read",
    ),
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
