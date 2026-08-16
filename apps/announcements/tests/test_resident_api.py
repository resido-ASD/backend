from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.announcements.models import Announcement, AnnouncementRead
from apps.announcements.selectors.resident import (
    count_unread_announcements_for_resident,
    get_announcement_for_resident,
    list_announcements_for_resident,
)
from apps.buildings.models import Building, Unit, UnitResident


class ResidentAnnouncementAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="resident_feed_manager",
            email="resident-feed-manager@example.com",
            first_name="Feed",
            last_name="Manager",
            role="manager",
            password="S3cure!Pass2026",
        )
        self.other_manager = User.objects.create_user(
            username="other_feed_manager",
            email="other-feed-manager@example.com",
            first_name="Other",
            last_name="Manager",
            role="manager",
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            username="feed_resident",
            email="feed-resident@example.com",
            first_name="Active",
            last_name="Resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.moved_out_resident = User.objects.create_user(
            username="moved_out_resident",
            email="moved-out-resident@example.com",
            first_name="Moved",
            last_name="Out",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Resident Feed Building",
            address="Main Street",
            manager=self.manager,
            total_floors=2,
            total_units=4,
        )
        self.other_building = Building.objects.create(
            name="Other Feed Building",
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

        now = timezone.now()
        self.older = Announcement.objects.create(
            building=self.building,
            author=self.manager,
            title="Older notice",
            content="Older content.",
            published_at=now - timedelta(hours=2),
        )
        self.newer = Announcement.objects.create(
            building=self.building,
            author=self.manager,
            title="Newer notice",
            content="Newer content.",
            published_at=now - timedelta(hours=1),
        )
        self.archived = Announcement.objects.create(
            building=self.building,
            author=self.manager,
            title="Archived notice",
            content="Archived content.",
            status=Announcement.Status.ARCHIVED,
            published_at=now - timedelta(hours=3),
        )
        self.other_announcement = Announcement.objects.create(
            building=self.other_building,
            author=self.other_manager,
            title="Other building notice",
            content="Other building content.",
            published_at=now,
        )
        self.feed_url = reverse("announcements:resident-feed")
        self.unread_count_url = reverse(
            "announcements:resident-unread-count",
        )
        self.client = APIClient()

    def test_feed_contains_only_current_building_published_announcements(self):
        self.client.force_authenticate(self.resident)

        response = self.client.get(self.feed_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            [item["id"] for item in response.data],
            [self.newer.id, self.older.id],
        )
        self.assertTrue(
            all(item["is_read"] is False for item in response.data),
        )
        self.assertTrue(
            all(item["read_at"] is None for item in response.data),
        )

    def test_detail_hides_archived_and_other_building_announcements(self):
        self.client.force_authenticate(self.resident)

        own_response = self.client.get(
            reverse("announcements:resident-detail", args=[self.newer.id]),
        )
        archived_response = self.client.get(
            reverse("announcements:resident-detail", args=[self.archived.id]),
        )
        other_response = self.client.get(
            reverse(
                "announcements:resident-detail",
                args=[self.other_announcement.id],
            ),
        )

        self.assertEqual(own_response.status_code, status.HTTP_200_OK)
        self.assertEqual(archived_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(other_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_moved_out_resident_cannot_view_or_read_announcements(self):
        self.client.force_authenticate(self.moved_out_resident)

        feed_response = self.client.get(self.feed_url)
        detail_response = self.client.get(
            reverse("announcements:resident-detail", args=[self.newer.id]),
        )
        read_response = self.client.patch(
            reverse("announcements:resident-mark-read", args=[self.newer.id]),
        )

        self.assertEqual(feed_response.status_code, status.HTTP_200_OK)
        self.assertEqual(feed_response.data, [])
        self.assertEqual(detail_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(read_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_mark_read_is_idempotent_and_updates_unread_count(self):
        self.client.force_authenticate(self.resident)
        read_url = reverse(
            "announcements:resident-mark-read",
            args=[self.newer.id],
        )

        before_response = self.client.get(self.unread_count_url)
        first_response = self.client.patch(read_url)
        second_response = self.client.patch(read_url)
        after_response = self.client.get(self.unread_count_url)

        self.assertEqual(before_response.data["unread_count"], 2)
        self.assertEqual(first_response.status_code, status.HTTP_200_OK)
        self.assertEqual(second_response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            first_response.data["read_at"],
            second_response.data["read_at"],
        )
        self.assertEqual(after_response.data["unread_count"], 1)
        self.assertEqual(AnnouncementRead.objects.count(), 1)

        detail_response = self.client.get(
            reverse("announcements:resident-detail", args=[self.newer.id]),
        )
        self.assertTrue(detail_response.data["is_read"])
        self.assertIsNotNone(detail_response.data["read_at"])

    def test_archived_and_other_building_announcements_cannot_be_marked_read(self):
        self.client.force_authenticate(self.resident)

        archived_response = self.client.patch(
            reverse(
                "announcements:resident-mark-read",
                args=[self.archived.id],
            ),
        )
        other_response = self.client.patch(
            reverse(
                "announcements:resident-mark-read",
                args=[self.other_announcement.id],
            ),
        )

        self.assertEqual(archived_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(other_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(AnnouncementRead.objects.count(), 0)

    def test_non_resident_cannot_use_resident_endpoints(self):
        self.client.force_authenticate(self.manager)

        feed_response = self.client.get(self.feed_url)
        count_response = self.client.get(self.unread_count_url)

        self.assertEqual(feed_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(count_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_resident_selector_query_counts_are_constant(self):
        with self.assertNumQueries(1):
            list(list_announcements_for_resident(resident=self.resident))

        with self.assertNumQueries(1):
            get_announcement_for_resident(
                resident=self.resident,
                announcement_id=self.newer.id,
            )

        with self.assertNumQueries(1):
            count_unread_announcements_for_resident(
                resident=self.resident,
            )
