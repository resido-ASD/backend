from django.urls import path

from apps.polls.api.views import (
    ManagerPollCollectionAPIView,
    ManagerPollDetailAPIView,
)


app_name = "polls"

urlpatterns = [
    path(
        "",
        ManagerPollCollectionAPIView.as_view(),
        name="manager-collection",
    ),
    path(
        "<int:poll_id>/",
        ManagerPollDetailAPIView.as_view(),
        name="manager-detail",
    ),
]