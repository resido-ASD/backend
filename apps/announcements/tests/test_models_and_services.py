from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from apps.announcements.exceptions import (
    AnnouncementAccessDeniedError,
    AnnouncementNotFoundError,
    InvalidAnnouncementTransitionError,
)
from apps.announcements.models import Announcement, AnnouncementRead
from apps.announcements.services.manager import (
    create_announcement,
    update_announcement,
)
from apps.announcements.services.resident import mark_announcement_as_read
from apps.buildings.models import Building, Unit, UnitResident


class AnnouncementModelAndServiceTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="announcement_manager",
            email="announcement-manager@example.com",
            first_name="Announcement",
            last_name="Manager",
            role="manager",
            password="S3cure!Pass2026",
        )
        self.other_manager = User.objects.create_user(
            username="other_announcement_manager",
            email="other-announcement-manager@example.com",
            first_name="Other",
            last_name="Manager",
            role="manager",
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            username="announcement_resident",
            email="announcement-resident@example.com",
            first_name="Announcement",
            last_name="Resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.outsider = User.objects.create_user(
            username="announcement_outsider",
            email="announcement-outsider@example.com",
            first_name="Outside",
            last_name="Resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Announcement Building",
            address="Main Street",
            manager=self.manager,
            total_floors=2,
            total_units=4,
        )
        self.other_building = Building.objects.create(
            name="Other Announcement Building",
            address="Other Street",
            manager=self.other_manager,
            total_floors=2,
            total_units=4,
        )
        unit = Unit.objects.create(
            building=self.building,
            unit_number="101",
            floor_number=1,
        )
        UnitResident.objects.create(unit=unit, resident=self.resident)

    def test_announcement_is_published_immediately_by_default(self):
        announcement = Announcement.objects.create(
            building=self.building,
            author=self.manager,
            title="Water outage",
            content="Water will be unavailable tomorrow.",
        )

        self.assertEqual(
            set(Announcement.Status.values),
            {Announcement.Status.PUBLISHED, Announcement.Status.ARCHIVED},
        )
        self.assertEqual(announcement.status, Announcement.Status.PUBLISHED)
        self.assertIsNotNone(announcement.published_at)

    def test_announcement_author_must_manage_building(self):
        announcement = Announcement(
            building=self.building,
            author=self.other_manager,
            title="Invalid author",
            content="Invalid author content.",
        )

        with self.assertRaises(ValidationError):
            announcement.full_clean()

    def test_manager_service_enforces_building_scope(self):
        announcement = create_announcement(
            manager=self.manager,
            building_id=self.building.id,
            title="Elevator maintenance",
            content="The elevator will be serviced.",
        )

        self.assertEqual(announcement.author_id, self.manager.id)
        self.assertEqual(announcement.status, Announcement.Status.PUBLISHED)

        with self.assertRaises(AnnouncementAccessDeniedError):
            create_announcement(
                manager=self.manager,
                building_id=self.other_building.id,
                title="No access",
                content="No access.",
            )

    def test_archived_announcement_cannot_be_updated(self):
        announcement = Announcement.objects.create(
            building=self.building,
            author=self.manager,
            title="Archived",
            content="Archived content.",
            status=Announcement.Status.ARCHIVED,
            published_at=timezone.now(),
        )

        with self.assertRaises(InvalidAnnouncementTransitionError):
            update_announcement(
                manager=self.manager,
                announcement_id=announcement.id,
                title="Changed",
            )

    def test_read_record_is_unique_and_marking_read_is_idempotent(self):
        announcement = Announcement.objects.create(
            building=self.building,
            author=self.manager,
            title="Meeting",
            content="Residents meeting tonight.",
        )

        first_read = mark_announcement_as_read(
            resident=self.resident,
            announcement_id=announcement.id,
        )
        second_read = mark_announcement_as_read(
            resident=self.resident,
            announcement_id=announcement.id,
        )

        self.assertEqual(first_read.id, second_read.id)
        self.assertEqual(first_read.read_at, second_read.read_at)
        self.assertEqual(AnnouncementRead.objects.count(), 1)

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                AnnouncementRead.objects.create(
                    announcement=announcement,
                    resident=self.resident,
                )

    def test_outside_resident_cannot_mark_announcement_read(self):
        announcement = Announcement.objects.create(
            building=self.building,
            author=self.manager,
            title="Private building notice",
            content="Only current residents can read this.",
        )

        with self.assertRaises(AnnouncementNotFoundError):
            mark_announcement_as_read(
                resident=self.outsider,
                announcement_id=announcement.id,
            )
