from django.urls import path

from apps.messenger.api.views.contacts import ContactListAPIView
from apps.messenger.api.views.conversations import (
    ConversationMarkReadAPIView,
    ConversationListCreateAPIView,
)
from apps.messenger.api.views.messages import (
    ConversationMessageListCreateAPIView,
)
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
    path(
        "conversations/",
        ConversationListCreateAPIView.as_view(),
        name="conversation-list-create",
    ),
    path(
        "conversations/<int:conversation_id>/messages/",
        ConversationMessageListCreateAPIView.as_view(),
        name="conversation-message-list-create",
    ),
    path(
        "conversations/<int:conversation_id>/read/",
        ConversationMarkReadAPIView.as_view(),
        name="conversation-mark-read",
    ),
]
