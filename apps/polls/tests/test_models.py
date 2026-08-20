from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

from apps.buildings.models import Building
from apps.polls.exceptions import (
    InsufficientPollOptionsError,
    InvalidPollOptionError,
    InvalidPollQuestionError,
)
from apps.polls.models import Poll, Vote
from apps.polls.services import create_poll


class PollModelTests(TestCase):
    def setUp(self):
        self.User = get_user_model()

        self.manager = self.User.objects.create_user(
            first_name="Poll",
            last_name="Manager",
            email="poll-manager@example.com",
            username="poll_manager",
            role="manager",
            manager_approval_status="approved",
            password="S3cure!Pass2026",
        )

        self.building = Building.objects.create(
            name="Poll Test Complex",
            address="Main Street",
            manager=self.manager,
            total_floors=5,
            total_units=20,
        )

    def test_create_poll_with_options(self):
        poll = create_poll(
            building=self.building,
            question="Should we install a water pump?",
            option_texts=["Yes", "No"],
        )

        self.assertEqual(
            poll.question,
            "Should we install a water pump?",
        )
        self.assertEqual(
            poll.options.count(),
            2,
        )

    def test_poll_is_open_by_default(self):
        poll = create_poll(
            building=self.building,
            question="Should we install a water pump?",
            option_texts=["Yes", "No"],
        )

        self.assertEqual(
            poll.status,
            Poll.Status.OPEN,
        )

    def test_poll_description_is_optional(self):
        poll = create_poll(
            building=self.building,
            question="Should we buy shared internet?",
            option_texts=["Yes", "No"],
        )

        self.assertEqual(
            poll.description,
            "",
        )

    def test_poll_can_have_optional_text_box(self):
        poll = create_poll(
            building=self.building,
            question="What color should the corridor be?",
            option_texts=["White", "Cream"],
            has_text_box=True,
        )

        self.assertTrue(poll.has_text_box)

    def test_poll_requires_at_least_two_options(self):
        with self.assertRaises(
            InsufficientPollOptionsError
        ):
            create_poll(
                building=self.building,
                question="Choose an option",
                option_texts=["Only one"],
            )

    def test_poll_question_cannot_be_blank(self):
        with self.assertRaises(
            InvalidPollQuestionError
        ):
            create_poll(
                building=self.building,
                question="   ",
                option_texts=["Yes", "No"],
            )

    def test_poll_option_cannot_be_blank(self):
        with self.assertRaises(
            InvalidPollOptionError
        ):
            create_poll(
                building=self.building,
                question="Choose an option",
                option_texts=["Yes", "   "],
            )

    def test_poll_creation_trims_question_and_options(self):
        poll = create_poll(
            building=self.building,
            question="  Corridor color?  ",
            option_texts=["  White  ", "  Cream  "],
        )

        self.assertEqual(
            poll.question,
            "Corridor color?",
        )
        self.assertEqual(
            list(
                poll.options.values_list(
                    "text",
                    flat=True,
                )
            ),
            ["White", "Cream"],
        )


class VoteConstraintTests(TestCase):
    def setUp(self):
        self.User = get_user_model()

        self.manager = self.User.objects.create_user(
            first_name="Poll",
            last_name="Manager",
            email="poll-manager-vote@example.com",
            username="poll_manager_vote",
            role="manager",
            manager_approval_status="approved",
            password="S3cure!Pass2026",
        )

        self.resident = self.User.objects.create_user(
            first_name="Poll",
            last_name="Resident",
            email="poll-resident@example.com",
            username="poll_resident",
            role="resident",
            password="S3cure!Pass2026",
        )

        self.building = Building.objects.create(
            name="Poll Vote Test Complex",
            address="Main Street",
            manager=self.manager,
            total_floors=5,
            total_units=20,
        )

        self.poll = create_poll(
            building=self.building,
            question="Should we install a water pump?",
            option_texts=["Yes", "No"],
            has_text_box=True,
        )

        self.options = list(
            self.poll.options.all()
        )

    def test_vote_can_have_optional_text_response(self):
        vote = Vote.objects.create(
            poll=self.poll,
            option=self.options[0],
            voter=self.resident,
            text_response="This would be useful.",
        )

        self.assertEqual(
            vote.text_response,
            "This would be useful.",
        )

    def test_vote_text_response_can_be_empty(self):
        vote = Vote.objects.create(
            poll=self.poll,
            option=self.options[0],
            voter=self.resident,
        )

        self.assertEqual(
            vote.text_response,
            "",
        )

    def test_user_cannot_vote_twice_in_same_poll(self):
        Vote.objects.create(
            poll=self.poll,
            option=self.options[0],
            voter=self.resident,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Vote.objects.create(
                    poll=self.poll,
                    option=self.options[1],
                    voter=self.resident,
                )