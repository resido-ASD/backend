from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.buildings.models import Building
from apps.polls.models import Poll
from apps.polls.services import create_poll


class ManagerPollAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.User = User
        self.client = APIClient()

        self.manager = User.objects.create_user(
            first_name="Poll",
            last_name="Manager",
            email="poll-manager-api@example.com",
            username="poll_manager_api",
            role=User.Role.MANAGER,
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.other_manager = User.objects.create_user(
            first_name="Other",
            last_name="Manager",
            email="other-poll-manager@example.com",
            username="other_poll_manager",
            role=User.Role.MANAGER,
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            first_name="Poll",
            last_name="Resident",
            email="poll-resident-api@example.com",
            username="poll_resident_api",
            role=User.Role.RESIDENT,
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Poll API Complex",
            address="Main Street",
            manager=self.manager,
            total_floors=5,
            total_units=20,
        )
        self.other_building = Building.objects.create(
            name="Other Poll Complex",
            address="Second Street",
            manager=self.other_manager,
            total_floors=3,
            total_units=10,
        )
        self.collection_url = reverse("polls:manager-collection")

    def poll_payload(self, *, building=None):
        return {
            "building_id": (building or self.building).id,
            "question": "Should we install a water pump?",
            "description": "Shared water pump for the building.",
            "has_text_box": True,
            "options": ["Yes", "No"],
        }

    def test_approved_manager_can_create_list_and_retrieve_own_poll(self):
        create_poll(
            building=self.other_building,
            question="Other manager poll",
            option_texts=["Yes", "No"],
        )
        self.client.force_authenticate(self.manager)

        create_response = self.client.post(
            self.collection_url,
            {
                **self.poll_payload(),
                "status": Poll.Status.CLOSED,
            },
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(create_response.data["building_id"], self.building.id)
        self.assertEqual(create_response.data["building_name"], self.building.name)
        self.assertEqual(create_response.data["status"], Poll.Status.OPEN)
        self.assertEqual(
            [option["text"] for option in create_response.data["options"]],
            ["Yes", "No"],
        )

        poll_id = create_response.data["id"]
        list_response = self.client.get(self.collection_url)
        detail_response = self.client.get(
            reverse("polls:manager-detail", args=[poll_id]),
        )

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_response.data), 1)
        self.assertEqual(list_response.data[0]["id"], poll_id)
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_response.data["id"], poll_id)

    def test_description_is_optional(self):
        self.client.force_authenticate(self.manager)
        payload = self.poll_payload()
        payload.pop("description")

        response = self.client.post(
            self.collection_url,
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["description"], "")

    def test_poll_requires_at_least_two_options(self):
        self.client.force_authenticate(self.manager)
        payload = self.poll_payload()
        payload["options"] = ["Only one"]

        response = self.client.post(
            self.collection_url,
            payload,
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Poll.objects.count(), 0)

    def test_blank_question_and_option_are_rejected(self):
        self.client.force_authenticate(self.manager)
        invalid_payloads = (
            {**self.poll_payload(), "question": "   "},
            {**self.poll_payload(), "options": ["Yes", "   "]},
        )

        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.client.post(
                    self.collection_url,
                    payload,
                    format="json",
                )
                self.assertEqual(
                    response.status_code,
                    status.HTTP_400_BAD_REQUEST,
                )

        self.assertEqual(Poll.objects.count(), 0)

    def test_other_managers_building_and_poll_are_hidden(self):
        other_poll = create_poll(
            building=self.other_building,
            question="Hidden poll",
            option_texts=["Yes", "No"],
        )
        self.client.force_authenticate(self.manager)

        create_response = self.client.post(
            self.collection_url,
            self.poll_payload(building=self.other_building),
            format="json",
        )
        detail_response = self.client.get(
            reverse("polls:manager-detail", args=[other_poll.id]),
        )

        self.assertEqual(create_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_pending_and_rejected_managers_are_forbidden(self):
        for approval_status in (
            self.User.ManagerApprovalStatus.PENDING,
            self.User.ManagerApprovalStatus.REJECTED,
        ):
            manager = self.User.objects.create_user(
                first_name="Unapproved",
                last_name="Manager",
                email=f"{approval_status}-poll-manager@example.com",
                username=f"{approval_status}_poll_manager",
                role=self.User.Role.MANAGER,
                manager_approval_status=approval_status,
                password="S3cure!Pass2026",
            )
            self.client.force_authenticate(manager)

            with self.subTest(approval_status=approval_status):
                list_response = self.client.get(self.collection_url)
                create_response = self.client.post(
                    self.collection_url,
                    self.poll_payload(),
                    format="json",
                )
                self.assertEqual(
                    list_response.status_code,
                    status.HTTP_403_FORBIDDEN,
                )
                self.assertEqual(
                    create_response.status_code,
                    status.HTTP_403_FORBIDDEN,
                )

    def test_non_manager_is_forbidden(self):
        self.client.force_authenticate(self.resident)

        response = self.client.get(self.collection_url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_inactive_manager_cannot_use_existing_access_token(self):
        access_token = str(RefreshToken.for_user(self.manager).access_token)
        self.manager.is_active = False
        self.manager.save(update_fields=("is_active",))
        self.client.force_authenticate(user=None)
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {access_token}",
        )

        response = self.client.get(self.collection_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_unauthenticated_user_is_rejected(self):
        response = self.client.get(self.collection_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_openapi_documents_manager_poll_endpoints(self):
        response = self.client.get(reverse("api-schema"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        paths = response.data["paths"]
        collection_path = "/api/polls/"
        detail_path = "/api/polls/{poll_id}/"

        self.assertIn("get", paths[collection_path])
        self.assertIn("post", paths[collection_path])
        self.assertIn("201", paths[collection_path]["post"]["responses"])
        self.assertIn("400", paths[collection_path]["post"]["responses"])
        self.assertIn("403", paths[collection_path]["post"]["responses"])
        self.assertIn("404", paths[collection_path]["post"]["responses"])
        self.assertIn("get", paths[detail_path])
        self.assertIn("404", paths[detail_path]["get"]["responses"])
