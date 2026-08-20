from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from apps.buildings.models import Building
from apps.polls.models import Poll, Vote
from apps.polls.selectors import get_poll_results_for_manager
from apps.polls.services import create_poll


class ManagerPollResultsAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.User = User
        self.client = APIClient()

        self.manager = User.objects.create_user(
            username="poll_results_manager",
            email="poll-results-manager@example.com",
            first_name="Poll",
            last_name="Manager",
            role=User.Role.MANAGER,
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.other_manager = User.objects.create_user(
            username="other_poll_results_manager",
            email="other-poll-results-manager@example.com",
            first_name="Other",
            last_name="Manager",
            role=User.Role.MANAGER,
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Poll Results Building",
            address="Main Street",
            manager=self.manager,
            total_floors=2,
            total_units=4,
        )
        self.other_building = Building.objects.create(
            name="Other Poll Results Building",
            address="Other Street",
            manager=self.other_manager,
            total_floors=2,
            total_units=4,
        )
        self.poll = create_poll(
            building=self.building,
            question="Install a pump?",
            option_texts=["Yes", "No", "Abstain"],
        )
        self.zero_vote_poll = create_poll(
            building=self.building,
            question="Paint the corridor?",
            option_texts=["White", "Cream"],
        )
        self.other_poll = create_poll(
            building=self.other_building,
            question="Other manager poll",
            option_texts=["First", "Second"],
        )

    def results_url(self, poll):
        return reverse("polls:manager-results", args=[poll.id])

    def close_url(self, poll):
        return reverse("polls:manager-close", args=[poll.id])

    def create_resident(self, suffix):
        return self.User.objects.create_user(
            username=f"results_resident_{suffix}",
            email=f"results-resident-{suffix}@example.com",
            first_name="Results",
            last_name="Resident",
            role=self.User.Role.RESIDENT,
            password="S3cure!Pass2026",
        )

    def test_manager_sees_aggregate_counts_and_percentages(self):
        options = list(self.poll.options.all())
        residents = [self.create_resident(index) for index in range(3)]
        Vote.objects.create(
            poll=self.poll,
            option=options[0],
            voter=residents[0],
        )
        Vote.objects.create(
            poll=self.poll,
            option=options[0],
            voter=residents[1],
        )
        Vote.objects.create(
            poll=self.poll,
            option=options[1],
            voter=residents[2],
        )
        self.client.force_authenticate(self.manager)

        response = self.client.get(self.results_url(self.poll))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_votes"], 3)
        self.assertEqual(
            [option["vote_count"] for option in response.data["options"]],
            [2, 1, 0],
        )
        self.assertEqual(
            [option["percentage"] for option in response.data["options"]],
            [66.67, 33.33, 0.0],
        )
        self.assertNotIn("voter", str(response.data).lower())
        self.assertNotIn("username", str(response.data).lower())

    def test_zero_vote_results_have_zero_percentages(self):
        self.client.force_authenticate(self.manager)

        response = self.client.get(self.results_url(self.zero_vote_poll))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_votes"], 0)
        self.assertEqual(
            [option["vote_count"] for option in response.data["options"]],
            [0, 0],
        )
        self.assertEqual(
            [option["percentage"] for option in response.data["options"]],
            [0.0, 0.0],
        )

    def test_other_managers_poll_is_hidden(self):
        self.client.force_authenticate(self.manager)

        results_response = self.client.get(self.results_url(self.other_poll))
        close_response = self.client.post(self.close_url(self.other_poll))

        self.assertEqual(
            results_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(
            close_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )

    def test_manager_can_close_open_poll(self):
        self.client.force_authenticate(self.manager)

        response = self.client.post(self.close_url(self.poll))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], Poll.Status.CLOSED)
        self.poll.refresh_from_db()
        self.assertEqual(self.poll.status, Poll.Status.CLOSED)

    def test_closing_closed_poll_is_rejected(self):
        self.client.force_authenticate(self.manager)
        first_response = self.client.post(self.close_url(self.poll))
        second_response = self.client.post(self.close_url(self.poll))

        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            second_response.status_code,
            status.HTTP_409_CONFLICT,
        )

    def test_pending_and_rejected_managers_are_forbidden(self):
        for approval_status in (
            self.User.ManagerApprovalStatus.PENDING,
            self.User.ManagerApprovalStatus.REJECTED,
        ):
            manager = self.User.objects.create_user(
                username=f"{approval_status}_results_manager",
                email=f"{approval_status}-results-manager@example.com",
                first_name="Unapproved",
                last_name="Manager",
                role=self.User.Role.MANAGER,
                manager_approval_status=approval_status,
                password="S3cure!Pass2026",
            )
            self.client.force_authenticate(manager)

            with self.subTest(approval_status=approval_status):
                results_response = self.client.get(
                    self.results_url(self.poll),
                )
                close_response = self.client.post(
                    self.close_url(self.poll),
                )
                self.assertEqual(
                    results_response.status_code,
                    status.HTTP_403_FORBIDDEN,
                )
                self.assertEqual(
                    close_response.status_code,
                    status.HTTP_403_FORBIDDEN,
                )

    def test_results_query_count_is_constant(self):
        with self.assertNumQueries(2):
            get_poll_results_for_manager(
                manager=self.manager,
                poll_id=self.poll.id,
            )

    def test_openapi_documents_results_and_close_endpoints(self):
        response = self.client.get(reverse("api-schema"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        paths = response.data["paths"]
        results_path = "/api/polls/{poll_id}/results/"
        close_path = "/api/polls/{poll_id}/close/"

        self.assertIn("get", paths[results_path])
        self.assertIn("404", paths[results_path]["get"]["responses"])
        self.assertIn("post", paths[close_path])
        self.assertIn("404", paths[close_path]["post"]["responses"])
        self.assertIn("409", paths[close_path]["post"]["responses"])
