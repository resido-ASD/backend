from django.urls import path

from apps.polls.api.views import (
    ManagerPollCloseAPIView,
    ManagerPollCollectionAPIView,
    ManagerPollDetailAPIView,
    ManagerPollResultsAPIView,
    ResidentPollDetailAPIView,
    ResidentPollFeedAPIView,
    ResidentPollVoteAPIView,
)


app_name = "polls"

urlpatterns = [
    path(
        "feed/",
        ResidentPollFeedAPIView.as_view(),
        name="resident-feed",
    ),
    path(
        "feed/<int:poll_id>/",
        ResidentPollDetailAPIView.as_view(),
        name="resident-detail",
    ),
    path(
        "feed/<int:poll_id>/vote/",
        ResidentPollVoteAPIView.as_view(),
        name="resident-vote",
    ),
    path(
        "",
        ManagerPollCollectionAPIView.as_view(),
        name="manager-collection",
    ),
    path(
        "<int:poll_id>/results/",
        ManagerPollResultsAPIView.as_view(),
        name="manager-results",
    ),
    path(
        "<int:poll_id>/close/",
        ManagerPollCloseAPIView.as_view(),
        name="manager-close",
    ),
    path(
        "<int:poll_id>/",
        ManagerPollDetailAPIView.as_view(),
        name="manager-detail",
    ),
]