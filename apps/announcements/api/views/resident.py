from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsResident
from apps.announcements.api.serializers.resident import (
    AnnouncementReadSerializer,
    ResidentAnnouncementSerializer,
    UnreadAnnouncementCountSerializer,
)
from apps.announcements.exceptions import AnnouncementNotFoundError
from apps.announcements.selectors.resident import (
    count_unread_announcements_for_resident,
    get_announcement_for_resident,
    list_announcements_for_resident,
)
from apps.announcements.services.resident import mark_announcement_as_read


class ResidentAnnouncementFeedAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="announcements_resident_feed",
        summary="List resident announcements",
        description=(
            "Returns published announcements only from buildings where the "
            "authenticated resident currently has an active residency. "
            "Results are ordered by publication time and include read status."
        ),
        tags=["Announcements"],
        responses={
            status.HTTP_200_OK: ResidentAnnouncementSerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only residents can view the announcement feed.",
            ),
        },
    )
    def get(self, request: Request) -> Response:
        announcements = list_announcements_for_resident(
            resident=request.user,
        )
        serializer = ResidentAnnouncementSerializer(
            announcements,
            many=True,
        )

        return Response(serializer.data, status=status.HTTP_200_OK)


class ResidentAnnouncementDetailAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="announcements_resident_retrieve",
        summary="Get resident announcement",
        description=(
            "Returns a published announcement only when the authenticated "
            "resident currently lives in its building."
        ),
        tags=["Announcements"],
        responses={
            status.HTTP_200_OK: ResidentAnnouncementSerializer,
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only residents can view resident announcements.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description=(
                    "The announcement does not exist, is not published, or "
                    "belongs to another building."
                ),
            ),
        },
    )
    def get(
        self,
        request: Request,
        announcement_id: int,
    ) -> Response:
        announcement = get_announcement_for_resident(
            resident=request.user,
            announcement_id=announcement_id,
        )

        if announcement is None:
            return Response(
                {"detail": "Announcement not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ResidentAnnouncementSerializer(announcement)
        return Response(serializer.data, status=status.HTTP_200_OK)


class ResidentUnreadAnnouncementCountAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="announcements_resident_unread_count",
        summary="Get unread announcement count",
        description=(
            "Returns the number of unread published announcements from the "
            "authenticated resident's current buildings."
        ),
        tags=["Announcements"],
        responses={
            status.HTTP_200_OK: UnreadAnnouncementCountSerializer,
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only residents can view unread counts.",
            ),
        },
    )
    def get(self, request: Request) -> Response:
        unread_count = count_unread_announcements_for_resident(
            resident=request.user,
        )
        serializer = UnreadAnnouncementCountSerializer(
            {"unread_count": unread_count},
        )

        return Response(serializer.data, status=status.HTTP_200_OK)


class MarkAnnouncementReadAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="announcements_resident_mark_read",
        summary="Mark announcement as read",
        description=(
            "Marks an accessible published announcement as read. Repeating "
            "the request is safe and preserves the original read time."
        ),
        tags=["Announcements"],
        request=None,
        responses={
            status.HTTP_200_OK: AnnouncementReadSerializer,
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only residents can mark announcements as read.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description=(
                    "The announcement does not exist, is not published, or "
                    "belongs to another building."
                ),
            ),
        },
    )
    def patch(
        self,
        request: Request,
        announcement_id: int,
    ) -> Response:
        try:
            read_record = mark_announcement_as_read(
                resident=request.user,
                announcement_id=announcement_id,
            )
        except AnnouncementNotFoundError:
            return Response(
                {"detail": "Announcement not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = AnnouncementReadSerializer(
            {
                "announcement_id": read_record.announcement_id,
                "is_read": True,
                "read_at": read_record.read_at,
            },
        )
        return Response(serializer.data, status=status.HTTP_200_OK)
