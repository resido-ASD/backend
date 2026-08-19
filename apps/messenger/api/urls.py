from django.urls import path

from apps.messenger.api.views.contacts import ContactListAPIView
from apps.messenger.api.views.search import UserSearchAPIView

app_name = "messenger"

urlpatterns = [
    path(
        "contacts/",
        ContactListAPIView.as_view(),
        name="contact-list",
    ),
    path(
        "users/search/",
        UserSearchAPIView.as_view(),
        name="user-search",
    ),
]
