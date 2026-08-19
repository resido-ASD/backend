from django.urls import path

from apps.messenger.api.views.contacts import ContactListAPIView

app_name = "messenger"

urlpatterns = [
    path(
        "contacts/",
        ContactListAPIView.as_view(),
        name="contact-list",
    ),
]
