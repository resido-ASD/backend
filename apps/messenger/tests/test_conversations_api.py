from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from apps.messenger.models import Conversation, Message


class ConversationMessageAPITests(APITestCase):
    password = "S3cure!Pass2026"

    def setUp(self):
        self.User = get_user_model()
        self.resident = self.create_user("resident", "Unit", "Resident")
        self.neighbor = self.create_user("neighbor", "Next", "Neighbor")
        self.outsider = self.create_user(
            "outsider",
            "Outside",
            "User",
            role=self.User.Role.SERVICE_WORKER,
        )
        self.inactive_user = self.create_user(
            "inactive",
            "Inactive",
            "User",
            is_active=False,
        )
        self.other_conversation = Conversation.objects.create(
            participant_one=self.neighbor,
            participant_two=self.outsider,
        )
        self.conversations_url = reverse(
            "messenger:conversation-list-create"
        )

    def create_user(
        self,
        username,
        first_name,
        last_name,
        role=None,
        is_active=True,
    ):
        return self.User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            first_name=first_name,
            last_name=last_name,
            role=role or self.User.Role.RESIDENT,
            password=self.password,
            is_active=is_active,
        )

    def messages_url(self, conversation_id):
        return reverse(
            "messenger:conversation-message-list-create",
            kwargs={"conversation_id": conversation_id},
        )

    def read_url(self, conversation_id):
        return reverse(
            "messenger:conversation-mark-read",
            kwargs={"conversation_id": conversation_id},
        )

    def authenticate(self, user=None):
        self.client.force_authenticate(user=user or self.resident)

    def test_user_can_create_conversation_with_any_active_user(self):
        self.authenticate()

        response = self.client.post(
            self.conversations_url,
            {"participant_id": self.outsider.pk},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        conversation = Conversation.objects.get(
            participant_one=min(self.resident.pk, self.outsider.pk),
            participant_two=max(self.resident.pk, self.outsider.pk),
        )
        self.assertEqual(response.data["id"], conversation.pk)

    def test_user_cannot_start_conversation_with_self(self):
        self.authenticate()

        response = self.client.post(
            self.conversations_url,
            {"participant_id": self.resident.pk},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_requesting_same_conversation_returns_existing_conversation(self):
        self.authenticate()
        first_response = self.client.post(
            self.conversations_url,
            {"participant_id": self.neighbor.pk},
            format="json",
        )
        second_response = self.client.post(
            self.conversations_url,
            {"participant_id": self.neighbor.pk},
            format="json",
        )

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            first_response.data["id"],
            second_response.data["id"],
        )
        self.assertEqual(
            Conversation.objects.filter(
                participant_one__in=(self.resident, self.neighbor),
                participant_two__in=(self.resident, self.neighbor),
            ).count(),
            1,
        )

    def test_inactive_user_cannot_start_conversation(self):
        self.authenticate()

        response = self.client.post(
            self.conversations_url,
            {"participant_id": self.inactive_user.pk},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_list_only_returns_authenticated_users_conversations(self):
        own_conversation = Conversation.objects.create(
            participant_one=self.resident,
            participant_two=self.neighbor,
        )
        self.authenticate()

        response = self.client.get(self.conversations_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data],
            [own_conversation.pk],
        )
        self.assertEqual(response.data[0]["unread_count"], 0)

    def test_conversation_list_includes_latest_message(self):
        conversation = Conversation.objects.create(
            participant_one=self.resident,
            participant_two=self.neighbor,
        )
        Message.objects.create(
            conversation=conversation,
            sender=self.resident,
            text="First message",
        )
        latest_message = Message.objects.create(
            conversation=conversation,
            sender=self.neighbor,
            text="Latest message",
        )
        self.authenticate()

        response = self.client.get(self.conversations_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0]["last_message"]["id"], latest_message.pk)
        self.assertEqual(
            response.data[0]["last_message"]["text"],
            "Latest message",
        )

    def test_both_participants_can_send_and_read_messages(self):
        conversation = Conversation.objects.create(
            participant_one=self.resident,
            participant_two=self.neighbor,
        )

        self.authenticate(self.resident)
        first_response = self.client.post(
            self.messages_url(conversation.pk),
            {"text": "Hello"},
            format="json",
        )
        self.assertEqual(
            first_response.status_code,
            status.HTTP_201_CREATED,
        )

        self.authenticate(self.neighbor)
        second_response = self.client.post(
            self.messages_url(conversation.pk),
            {"text": "Hi"},
            format="json",
        )
        messages_response = self.client.get(
            self.messages_url(conversation.pk)
        )

        self.assertEqual(
            second_response.status_code,
            status.HTTP_201_CREATED,
        )
        self.assertEqual(messages_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [message["text"] for message in messages_response.data],
            ["Hello", "Hi"],
        )

    def test_unread_count_is_for_received_messages_only(self):
        conversation = Conversation.objects.create(
            participant_one=self.resident,
            participant_two=self.neighbor,
        )

        self.authenticate(self.neighbor)
        self.client.post(
            self.messages_url(conversation.pk),
            {"text": "Received by resident"},
            format="json",
        )

        self.authenticate(self.resident)
        self.client.post(
            self.messages_url(conversation.pk),
            {"text": "Sent by resident"},
            format="json",
        )
        response = self.client.get(self.conversations_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data[0]["unread_count"], 1)

    def test_mark_read_updates_messages_and_unread_count(self):
        conversation = Conversation.objects.create(
            participant_one=self.resident,
            participant_two=self.neighbor,
        )

        self.authenticate(self.neighbor)
        self.client.post(
            self.messages_url(conversation.pk),
            {"text": "Unread message"},
            format="json",
        )

        self.authenticate(self.resident)
        before_response = self.client.get(self.conversations_url)
        self.assertEqual(before_response.data[0]["unread_count"], 1)

        read_response = self.client.post(self.read_url(conversation.pk))
        messages_response = self.client.get(
            self.messages_url(conversation.pk)
        )
        after_response = self.client.get(self.conversations_url)

        self.assertEqual(read_response.status_code, status.HTTP_200_OK)
        self.assertEqual(read_response.data["marked_count"], 1)
        self.assertTrue(messages_response.data[0]["is_read"])
        self.assertEqual(after_response.data[0]["unread_count"], 0)

        second_read_response = self.client.post(
            self.read_url(conversation.pk)
        )
        self.assertEqual(second_read_response.data["marked_count"], 0)

    def test_mark_read_does_not_mark_users_own_messages(self):
        conversation = Conversation.objects.create(
            participant_one=self.resident,
            participant_two=self.neighbor,
        )
        own_message = Message.objects.create(
            conversation=conversation,
            sender=self.resident,
            text="My message",
        )
        self.authenticate(self.resident)

        response = self.client.post(self.read_url(conversation.pk))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        own_message.refresh_from_db()
        self.assertFalse(own_message.is_read)

    def test_non_participant_cannot_mark_messages_read(self):
        conversation = Conversation.objects.create(
            participant_one=self.resident,
            participant_two=self.neighbor,
        )
        self.authenticate(self.outsider)

        response = self.client.post(self.read_url(conversation.pk))

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_non_participant_cannot_read_or_send_messages(self):
        conversation = Conversation.objects.create(
            participant_one=self.resident,
            participant_two=self.neighbor,
        )
        self.authenticate(self.outsider)

        get_response = self.client.get(
            self.messages_url(conversation.pk)
        )
        post_response = self.client.post(
            self.messages_url(conversation.pk),
            {"text": "Not allowed"},
            format="json",
        )

        self.assertEqual(get_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            post_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_empty_message_is_rejected(self):
        conversation = Conversation.objects.create(
            participant_one=self.resident,
            participant_two=self.neighbor,
        )
        self.authenticate()

        response = self.client.post(
            self.messages_url(conversation.pk),
            {"text": "   "},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unauthenticated_user_cannot_access_conversations(self):
        response = self.client.get(self.conversations_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_unauthenticated_user_cannot_access_messages_or_mark_read(self):
        conversation = Conversation.objects.create(
            participant_one=self.resident,
            participant_two=self.neighbor,
        )

        messages_response = self.client.get(
            self.messages_url(conversation.pk)
        )
        read_response = self.client.post(self.read_url(conversation.pk))

        self.assertEqual(
            messages_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            read_response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
