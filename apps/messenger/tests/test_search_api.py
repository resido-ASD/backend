from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase


class UserSearchAPITests(APITestCase):
    password = "S3cure!Pass2026"

    def setUp(self):
        self.User = get_user_model()
        self.resident = self.create_user(
            username="resident",
            first_name="Unit",
            last_name="Resident",
            role=self.User.Role.RESIDENT,
        )
        self.outside_resident = self.create_user(
            username="outside_neighbor",
            first_name="Outside",
            last_name="Resident",
            role=self.User.Role.RESIDENT,
        )
        self.worker = self.create_user(
            username="maintenance_worker",
            first_name="Service",
            last_name="Worker",
            role=self.User.Role.SERVICE_WORKER,
        )
        self.inactive_worker = self.create_user(
            username="inactive_worker",
            first_name="Inactive",
            last_name="Worker",
            role=self.User.Role.SERVICE_WORKER,
            is_active=False,
        )
        self.url = reverse("messenger:user-search")

    def create_user(
        self,
        *,
        username,
        first_name,
        last_name,
        role,
        is_active=True,
    ):
        return self.User.objects.create_user(
            username=username,
            email=f"{username}@example.com",
            first_name=first_name,
            last_name=last_name,
            role=role,
            password=self.password,
            is_active=is_active,
        )

    def search_usernames(self, query):
        response = self.client.get(self.url, {"q": query})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        return {user["username"] for user in response.data}

    def test_authenticated_user_can_search_users_outside_building(self):
        self.client.force_authenticate(user=self.resident)

        self.assertEqual(
            self.search_usernames("outside_neighbor"),
            {"outside_neighbor"},
        )

    def test_search_matches_username_and_names(self):
        self.client.force_authenticate(user=self.resident)

        self.assertEqual(
            self.search_usernames("maintenance"),
            {"maintenance_worker"},
        )
        self.assertEqual(
            self.search_usernames("Service"),
            {"maintenance_worker"},
        )
        self.assertEqual(
            self.search_usernames("Resident"),
            {"outside_neighbor"},
        )

    def test_search_returns_service_workers(self):
        self.client.force_authenticate(user=self.resident)

        self.assertEqual(
            self.search_usernames("worker"),
            {"maintenance_worker"},
        )

    def test_inactive_users_are_not_searchable(self):
        self.client.force_authenticate(user=self.resident)

        self.assertEqual(
            self.search_usernames("inactive_worker"),
            set(),
        )

    def test_current_user_is_not_returned(self):
        self.client.force_authenticate(user=self.resident)

        self.assertEqual(
            self.search_usernames("resident"),
            {"outside_neighbor"},
        )

    def test_blank_search_returns_empty_list(self):
        self.client.force_authenticate(user=self.resident)

        self.assertEqual(self.search_usernames("   "), set())

    def test_unauthenticated_user_cannot_search(self):
        response = self.client.get(self.url, {"q": "worker"})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
