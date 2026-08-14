from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from apps.announcements.models import Announcement
from apps.buildings.models import Building


class ManagerAnnouncementAPITests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.manager = User.objects.create_user(
            username="manager_api",
            email="manager-api@example.com",
            first_name="Main",
            last_name="Manager",
            role="manager",
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.other_manager = User.objects.create_user(
            username="other_manager_api",
            email="other-manager-api@example.com",
            first_name="Other",
            last_name="Manager",
            role="manager",
            manager_approval_status=User.ManagerApprovalStatus.APPROVED,
            password="S3cure!Pass2026",
        )
        self.resident = User.objects.create_user(
            username="resident_manager_api",
            email="resident-manager-api@example.com",
            first_name="Test",
            last_name="Resident",
            role="resident",
            password="S3cure!Pass2026",
        )
        self.building = Building.objects.create(
            name="Manager API Building",
            address="Main Street",
            manager=self.manager,
            total_floors=2,
            total_units=4,
        )
        self.other_building = Building.objects.create(
            name="Other Manager API Building",
            address="Other Street",
            manager=self.other_manager,
            total_floors=2,
            total_units=4,
        )
        self.collection_url = reverse("announcements:manager-collection")
        self.client = APIClient()

    def announcement_payload(self, *, building=None):
        return {
            "building_id": (building or self.building).id,
            "title": "Water outage",
            "content": "Water will be unavailable tomorrow.",
        }

    def test_create_list_and_detail_flow_is_scoped_to_manager(self):
        Announcement.objects.create(
            building=self.other_building,
            author=self.other_manager,
            title="Other manager notice",
            content="Other manager content.",
        )
        self.client.force_authenticate(self.manager)

        create_response = self.client.post(
            self.collection_url,
            {
                **self.announcement_payload(),
                "status": Announcement.Status.ARCHIVED,
                "published_at": "2000-01-01T00:00:00Z",
            },
            format="json",
        )

        self.assertEqual(create_response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(
            create_response.data["status"],
            Announcement.Status.PUBLISHED,
        )
        self.assertNotEqual(
            create_response.data["published_at"],
            "2000-01-01T00:00:00Z",
        )

        announcement_id = create_response.data["id"]
        list_response = self.client.get(self.collection_url)
        detail_response = self.client.get(
            reverse("announcements:manager-detail", args=[announcement_id]),
        )

        self.assertEqual(list_response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_response.data), 1)
        self.assertEqual(list_response.data[0]["id"], announcement_id)
        self.assertEqual(detail_response.status_code, status.HTTP_200_OK)

    def test_manager_updates_and_deletes_own_announcement(self):
        announcement = Announcement.objects.create(
            building=self.building,
            author=self.manager,
            title="Original title",
            content="Original content.",
        )
        detail_url = reverse(
            "announcements:manager-detail",
            args=[announcement.id],
        )
        self.client.force_authenticate(self.manager)

        update_response = self.client.patch(
            detail_url,
            {"title": "Updated title"},
            format="json",
        )
        delete_response = self.client.delete(detail_url)

        self.assertEqual(update_response.status_code, status.HTTP_200_OK)
        self.assertEqual(update_response.data["title"], "Updated title")
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Announcement.objects.filter(pk=announcement.id).exists())

    def test_manager_cannot_access_another_managers_announcement(self):
        announcement = Announcement.objects.create(
            building=self.other_building,
            author=self.other_manager,
            title="Other manager notice",
            content="Other manager content.",
        )
        detail_url = reverse(
            "announcements:manager-detail",
            args=[announcement.id],
        )
        self.client.force_authenticate(self.manager)

        create_response = self.client.post(
            self.collection_url,
            self.announcement_payload(building=self.other_building),
            format="json",
        )
        retrieve_response = self.client.get(detail_url)
        update_response = self.client.patch(
            detail_url,
            {"title": "Unauthorized change"},
            format="json",
        )
        delete_response = self.client.delete(detail_url)

        self.assertEqual(create_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(retrieve_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(update_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(delete_response.status_code, status.HTTP_404_NOT_FOUND)

    def test_archived_announcement_is_immutable(self):
        announcement = Announcement.objects.create(
            building=self.building,
            author=self.manager,
            title="Archived notice",
            content="Archived content.",
            status=Announcement.Status.ARCHIVED,
            published_at=timezone.now(),
        )
        self.client.force_authenticate(self.manager)

        response = self.client.patch(
            reverse("announcements:manager-detail", args=[announcement.id]),
            {"title": "Changed title"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    def test_non_manager_cannot_use_manager_endpoints(self):
        self.client.force_authenticate(self.resident)

        list_response = self.client.get(self.collection_url)
        create_response = self.client.post(
            self.collection_url,
            self.announcement_payload(),
            format="json",
        )

        self.assertEqual(list_response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(create_response.status_code, status.HTTP_403_FORBIDDEN)

    def test_invalid_payload_and_unknown_building_are_rejected(self):
        self.client.force_authenticate(self.manager)

        invalid_response = self.client.post(
            self.collection_url,
            {
                "building_id": self.building.id,
                "title": "",
                "content": "",
            },
            format="json",
        )
        missing_response = self.client.post(
            self.collection_url,
            {
                **self.announcement_payload(),
                "building_id": self.other_building.id + 1000,
            },
            format="json",
        )

        self.assertEqual(invalid_response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(missing_response.status_code, status.HTTP_404_NOT_FOUND)
