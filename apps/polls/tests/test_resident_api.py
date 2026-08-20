from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from apps.buildings.models import Building, Unit, UnitResident
from apps.polls.models import Poll, Vote
from apps.polls.selectors import (
    get_poll_for_resident,
    list_polls_for_resident,
)
from apps.polls.services import create_poll


class ResidentPollAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="resident_poll_manager",
            email="resident-poll-manager@example.com",
            first_name="Poll",
            last_name="Manager",
            role=User.Role.MANAGER,
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.other_manager = User.objects.create_user(
            username="other_resident_poll_manager",
            email="other-resident-poll-manager@example.com",
            first_name="Other",
            last_name="Manager",
            role=User.Role.MANAGER,
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            username="poll_resident",
            email="poll-resident@example.com",
            first_name="Active",
            last_name="Resident",
            role=User.Role.RESIDENT,
            password="S3cure!Pass2026",
        )
        self.moved_out_resident = User.objects.create_user(
            username="moved_out_poll_resident",
            email="moved-out-poll-resident@example.com",
            first_name="Moved",
            last_name="Out",
            role=User.Role.RESIDENT,
            password="S3cure!Pass2026",
        )
        self.outsider = User.objects.create_user(
            username="outside_poll_resident",
            email="outside-poll-resident@example.com",
            first_name="Outside",
            last_name="Resident",
            role=User.Role.RESIDENT,
            password="S3cure!Pass2026",
        )

        self.building = Building.objects.create(
            name="Resident Poll Building",
            address="Main Street",
            manager=self.manager,
            total_floors=2,
            total_units=4,
        )
        self.other_building = Building.objects.create(
            name="Other Poll Building",
            address="Other Street",
            manager=self.other_manager,
            total_floors=2,
            total_units=4,
        )
        first_unit = Unit.objects.create(
            building=self.building,
            unit_number="101",
            floor_number=1,
        )
        second_unit = Unit.objects.create(
            building=self.building,
            unit_number="102",
            floor_number=1,
        )
        UnitResident.objects.create(
            unit=first_unit,
            resident=self.resident,
        )
        UnitResident.objects.create(
            unit=second_unit,
            resident=self.resident,
        )
        UnitResident.objects.create(
            unit=first_unit,
            resident=self.moved_out_resident,
            moved_out_at=timezone.localdate() - timedelta(days=1),
        )

        self.open_poll = create_poll(
            building=self.building,
            question="Install a water pump?",
            option_texts=["Yes", "No"],
            has_text_box=True,
        )
        self.closed_poll = create_poll(
            building=self.building,
            question="Paint the corridor?",
            option_texts=["White", "Cream"],
        )
        self.closed_poll.status = Poll.Status.CLOSED
        self.closed_poll.save(update_fields=("status", "updated_at"))
        self.other_poll = create_poll(
            building=self.other_building,
            question="Other building poll",
            option_texts=["First", "Second"],
        )

        self.feed_url = reverse("polls:resident-feed")
        self.client = APIClient()

    def vote_url(self, poll):
        return reverse("polls:resident-vote", args=[poll.id])

    def detail_url(self, poll):
        return reverse("polls:resident-detail", args=[poll.id])

    def test_feed_contains_each_current_building_poll_once(self):
        self.client.force_authenticate(self.resident)

        response = self.client.get(self.feed_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            {item["id"] for item in response.data},
            {self.open_poll.id, self.closed_poll.id},
        )
        self.assertEqual(len(response.data), 2)

    def test_detail_hides_other_building_and_inactive_membership_polls(self):
        self.client.force_authenticate(self.resident)
        own_response = self.client.get(self.detail_url(self.open_poll))
        other_response = self.client.get(self.detail_url(self.other_poll))

        self.client.force_authenticate(self.moved_out_resident)
        moved_out_response = self.client.get(self.detail_url(self.open_poll))
        moved_out_feed_response = self.client.get(self.feed_url)

        self.assertEqual(own_response.status_code, status.HTTP_200_OK)
        self.assertEqual(other_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            moved_out_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(moved_out_feed_response.status_code, status.HTTP_200_OK)
        self.assertEqual(moved_out_feed_response.data, [])

    def test_resident_can_vote_once_in_open_poll(self):
        self.client.force_authenticate(self.resident)
        option = self.open_poll.options.first()

        response = self.client.post(
            self.vote_url(self.open_poll),
            {
                "option_id": option.id,
                "text_response": "A pump would be useful.",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["poll_id"], self.open_poll.id)
        self.assertEqual(response.data["option_id"], option.id)
        self.assertNotIn("voter", response.data)
        self.assertTrue(
            Vote.objects.filter(
                poll=self.open_poll,
                option=option,
                voter=self.resident,
            ).exists(),
        )

    def test_duplicate_vote_is_rejected(self):
        self.client.force_authenticate(self.resident)
        options = list(self.open_poll.options.all())
        Vote.objects.create(
            poll=self.open_poll,
            option=options[0],
            voter=self.resident,
        )

        response = self.client.post(
            self.vote_url(self.open_poll),
            {"option_id": options[1].id},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(
            Vote.objects.filter(
                poll=self.open_poll,
                voter=self.resident,
            ).count(),
            1,
        )

    def test_option_from_another_poll_is_rejected(self):
        self.client.force_authenticate(self.resident)
        other_option = self.other_poll.options.first()

        response = self.client.post(
            self.vote_url(self.open_poll),
            {"option_id": other_option.id},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Vote.objects.count(), 0)

    def test_closed_poll_rejects_vote(self):
        self.client.force_authenticate(self.resident)
        option = self.closed_poll.options.first()

        response = self.client.post(
            self.vote_url(self.closed_poll),
            {"option_id": option.id},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(Vote.objects.count(), 0)

    def test_other_building_and_missing_membership_reject_vote(self):
        option = self.other_poll.options.first()
        self.client.force_authenticate(self.resident)
        other_response = self.client.post(
            self.vote_url(self.other_poll),
            {"option_id": option.id},
            format="json",
        )

        self.client.force_authenticate(self.outsider)
        own_option = self.open_poll.options.first()
        outsider_response = self.client.post(
            self.vote_url(self.open_poll),
            {"option_id": own_option.id},
            format="json",
        )

        self.assertEqual(other_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(
            outsider_response.status_code,
            status.HTTP_404_NOT_FOUND,
        )
        self.assertEqual(Vote.objects.count(), 0)

    def test_text_response_requires_enabled_text_box(self):
        self.client.force_authenticate(self.resident)
        option = self.closed_poll.options.first()
        self.closed_poll.status = Poll.Status.OPEN
        self.closed_poll.save(update_fields=("status", "updated_at"))

        response = self.client.post(
            self.vote_url(self.closed_poll),
            {
                "option_id": option.id,
                "text_response": "Unexpected text",
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Vote.objects.count(), 0)

    def test_non_resident_cannot_use_resident_endpoints(self):
        self.client.force_authenticate(self.manager)

        feed_response = self.client.get(self.feed_url)
        vote_response = self.client.post(
            self.vote_url(self.open_poll),
            {"option_id": self.open_poll.options.first().id},
            format="json",
        )

        self.assertEqual(feed_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(vote_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_inactive_resident_cannot_use_existing_access_token(self):
        access_token = str(RefreshToken.for_user(self.resident).access_token)
        self.resident.is_active = False
        self.resident.save(update_fields=("is_active",))
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {access_token}",
        )

        response = self.client.get(self.feed_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_resident_selector_query_counts_are_constant(self):
        with self.assertNumQueries(2):
            list(list_polls_for_resident(resident=self.resident))

        with self.assertNumQueries(2):
            get_poll_for_resident(
                resident=self.resident,
                poll_id=self.open_poll.id,
            )

    def test_openapi_documents_resident_poll_endpoints(self):
        response = self.client.get(reverse("api-schema"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        paths = response.data["paths"]
        feed_path = "/api/polls/feed/"
        detail_path = "/api/polls/feed/{poll_id}/"
        vote_path = "/api/polls/feed/{poll_id}/vote/"

        self.assertIn("get", paths[feed_path])
        self.assertIn("get", paths[detail_path])
        self.assertIn("post", paths[vote_path])
        self.assertIn("201", paths[vote_path]["post"]["responses"])
        self.assertIn("400", paths[vote_path]["post"]["responses"])
        self.assertIn("404", paths[vote_path]["post"]["responses"])
        self.assertIn("409", paths[vote_path]["post"]["responses"])
