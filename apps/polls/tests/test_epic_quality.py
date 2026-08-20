from io import StringIO

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.buildings.models import Building, Unit, UnitResident
from apps.polls.models import Poll, Vote
from apps.polls.services import create_poll


class PollEpicIntegrationTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.client = APIClient()
        self.manager = User.objects.create_user(
            username="poll_epic_manager",
            email="poll-epic-manager@example.com",
            first_name="Poll",
            last_name="Manager",
            role=User.Role.MANAGER,
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            username="poll_epic_resident",
            email="poll-epic-resident@example.com",
            first_name="Poll",
            last_name="Resident",
            role=User.Role.RESIDENT,
            password="S3cure!Pass2026",
        )
        self.second_resident = User.objects.create_user(
            username="second_poll_epic_resident",
            email="second-poll-epic-resident@example.com",
            first_name="Second",
            last_name="Resident",
            role=User.Role.RESIDENT,
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Poll Epic Building",
            address="Main Street",
            manager=self.manager,
            total_floors=2,
            total_units=4,
        )
        self.unit = Unit.objects.create(
            building=self.building,
            unit_number="101",
            floor_number=1,
        )
        UnitResident.objects.create(
            unit=self.unit,
            resident=self.resident,
        )
        UnitResident.objects.create(
            unit=self.unit,
            resident=self.second_resident,
        )

    def test_complete_poll_workflow(self):
        self.client.force_authenticate(self.manager)
        create_response = self.client.post(
            reverse("polls:manager-collection"),
            {
                "building_id": self.building.id,
                "question": "Install a shared water pump?",
                "description": "Final building decision.",
                "options": ["Yes", "No"],
            },
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        poll_id = create_response.data["id"]
        option_id = create_response.data["options"][0]["id"]

        self.client.force_authenticate(self.resident)
        feed_response = self.client.get(reverse("polls:resident-feed"))
        detail_response = self.client.get(
            reverse("polls:resident-detail", args=[poll_id]),
        )
        vote_response = self.client.post(
            reverse("polls:resident-vote", args=[poll_id]),
            {"option_id": option_id},
            format="json",
        )
        duplicate_response = self.client.post(
            reverse("polls:resident-vote", args=[poll_id]),
            {"option_id": option_id},
            format="json",
        )

        self.assertEqual(feed_response.status_code, status.HTTP_200_OK)
        self.assertEqual([item["id"] for item in feed_response.data], [poll_id])
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)
        self.assertEqual(vote_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            duplicate_response.status_code,
            status.HTTP_409_CONFLICT,
        )

        self.client.force_authenticate(self.manager)
        results_response = self.client.get(
            reverse("polls:manager-results", args=[poll_id]),
        )
        close_response = self.client.post(
            reverse("polls:manager-close", args=[poll_id]),
        )

        self.assertEqual(results_response.status_code, status.HTTP_200_OK)
        self.assertEqual(results_response.data["total_votes"], 1)
        self.assertEqual(
            [option["vote_count"] for option in results_response.data["options"]],
            [1, 0],
        )
        self.assertNotIn("voter", str(results_response.data).lower())
        self.assertEqual(close_response.status_code, status.HTTP_200_OK)
        self.assertEqual(close_response.data["status"], Poll.Status.CLOSED)

        self.client.force_authenticate(self.second_resident)
        closed_vote_response = self.client.post(
            reverse("polls:resident-vote", args=[poll_id]),
            {"option_id": option_id},
            format="json",
        )

        self.assertEqual(
            closed_vote_response.status_code,
            status.HTTP_409_CONFLICT,
        )
        self.assertEqual(Vote.objects.filter(poll_id=poll_id).count(), 1)


class PollEndpointQueryCountTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.client = APIClient()
        self.manager = User.objects.create_user(
            username="poll_query_manager",
            email="poll-query-manager@example.com",
            first_name="Query",
            last_name="Manager",
            role=User.Role.MANAGER,
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            username="poll_query_resident",
            email="poll-query-resident@example.com",
            first_name="Query",
            last_name="Resident",
            role=User.Role.RESIDENT,
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Poll Query Building",
            address="Main Street",
            manager=self.manager,
            total_floors=2,
            total_units=4,
        )
        unit = Unit.objects.create(
            building=self.building,
            unit_number="101",
            floor_number=1,
        )
        UnitResident.objects.create(
            unit=unit,
            resident=self.resident,
        )
        self.polls = [
            create_poll(
                building=self.building,
                question=f"Poll question {index}?",
                option_texts=["First", "Second", "Third"],
            )
            for index in range(5)
        ]
        Vote.objects.create(
            poll=self.polls[0],
            option=self.polls[0].options.first(),
            voter=self.resident,
        )

    def test_manager_list_endpoint_has_constant_query_count(self):
        self.client.force_authenticate(self.manager)

        with self.assertNumQueries(2):
            response = self.client.get(reverse("polls:manager-collection"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 5)

    def test_resident_feed_endpoint_has_constant_query_count(self):
        self.client.force_authenticate(self.resident)

        with self.assertNumQueries(2):
            response = self.client.get(reverse("polls:resident-feed"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 5)

    def test_results_endpoint_has_constant_query_count(self):
        self.client.force_authenticate(self.manager)

        with self.assertNumQueries(2):
            response = self.client.get(
                reverse("polls:manager-results", args=[self.polls[0].id]),
            )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_votes"], 1)


class PollOpenAPITests(TestCase):
    def test_all_poll_endpoints_exist_in_openapi_schema(self):
        response = APIClient().get(reverse("api-schema"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        paths = response.data["paths"]
        expected_operations = {
            "/api/polls/": {"get", "post"},
            "/api/polls/{poll_id}/": {"get"},
            "/api/polls/feed/": {"get"},
            "/api/polls/feed/{poll_id}/": {"get"},
            "/api/polls/feed/{poll_id}/vote/": {"post"},
            "/api/polls/{poll_id}/results/": {"get"},
            "/api/polls/{poll_id}/close/": {"post"},
        }

        for path, operations in expected_operations.items():
            with self.subTest(path=path):
                self.assertTrue(operations.issubset(paths[path]))

    def test_openapi_schema_validates(self):
        output = StringIO()

        call_command("spectacular", validate=True, stdout=output)

        self.assertIn("openapi:", output.getvalue())
