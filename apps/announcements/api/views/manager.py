from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManager
from apps.announcements.api.serializers.manager import (
    CreateAnnouncementSerializer,
    ManagerAnnouncementSerializer,
    UpdateAnnouncementSerializer,
)
from apps.announcements.exceptions import (
    AnnouncementAccessDeniedError,
    AnnouncementNotFoundError,
    BuildingNotFoundError,
    InvalidAnnouncementTransitionError,
)
from apps.announcements.selectors.manager import (
    get_announcement_for_manager,
    list_announcements_for_manager,
)
from apps.announcements.services.manager import (
    create_announcement,
    delete_announcement,
    update_announcement,
)


class ManagerAnnouncementCollectionAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="announcements_manager_list",
        summary="List managed announcements",
        description=(
            "Returns announcements belonging only to buildings managed by "
            "the authenticated manager."
        ),
        tags=["Announcements"],
        responses={
            status.HTTP_200_OK: ManagerAnnouncementSerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only managers can manage announcements.",
            ),
        },
    )
    def get(self, request: Request) -> Response:
        announcements = list_announcements_for_manager(
            manager=request.user,
        )
        serializer = ManagerAnnouncementSerializer(
            announcements,
            many=True,
        )

        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        operation_id="announcements_manager_create",
        summary="Create and publish announcement",
        description=(
            "Creates and immediately publishes an announcement in a building "
            "managed by the authenticated manager. Author, published status, "
            "and publication time are assigned automatically."
        ),
        tags=["Announcements"],
        request=CreateAnnouncementSerializer,
        responses={
            status.HTTP_201_CREATED: ManagerAnnouncementSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description="Request data is invalid.",
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="The manager does not manage this building.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description="The selected building does not exist.",
            ),
        },
    )
    def post(self, request: Request) -> Response:
        input_serializer = CreateAnnouncementSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        try:
            announcement = create_announcement(
                manager=request.user,
                **input_serializer.validated_data,
            )
        except BuildingNotFoundError:
            return Response(
                {"detail": "Building not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except AnnouncementAccessDeniedError:
            return Response(
                {"detail": "You cannot manage this building."},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = ManagerAnnouncementSerializer(announcement)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class ManagerAnnouncementDetailAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="announcements_manager_retrieve",
        summary="Get managed announcement",
        description=(
            "Returns an announcement only when it belongs to a building "
            "managed by the authenticated manager."
        ),
        tags=["Announcements"],
        responses={
            status.HTTP_200_OK: ManagerAnnouncementSerializer,
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only managers can manage announcements.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description="The announcement does not exist or is inaccessible.",
            ),
        },
    )
    def get(
        self,
        request: Request,
        announcement_id: int,
    ) -> Response:
        announcement = get_announcement_for_manager(
            manager=request.user,
            announcement_id=announcement_id,
        )

        if announcement is None:
            return Response(
                {"detail": "Announcement not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ManagerAnnouncementSerializer(announcement)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        operation_id="announcements_manager_update",
        summary="Update managed announcement",
        description=(
            "Updates the title or content of a managed published announcement. "
            "Archived announcements are immutable."
        ),
        tags=["Announcements"],
        request=UpdateAnnouncementSerializer,
        responses={
            status.HTTP_200_OK: ManagerAnnouncementSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description="Request data is invalid.",
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only managers can manage announcements.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description="The announcement does not exist or is inaccessible.",
            ),
            status.HTTP_409_CONFLICT: OpenApiResponse(
                description="Archived announcements cannot be updated.",
            ),
        },
    )
    def patch(
        self,
        request: Request,
        announcement_id: int,
    ) -> Response:
        input_serializer = UpdateAnnouncementSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        try:
            announcement = update_announcement(
                manager=request.user,
                announcement_id=announcement_id,
                **input_serializer.validated_data,
            )
        except AnnouncementNotFoundError:
            return Response(
                {"detail": "Announcement not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except InvalidAnnouncementTransitionError:
            return Response(
                {"detail": "Archived announcements cannot be updated."},
                status=status.HTTP_409_CONFLICT,
            )

        serializer = ManagerAnnouncementSerializer(announcement)
        return Response(serializer.data, status=status.HTTP_200_OK)

    @extend_schema(
        operation_id="announcements_manager_delete",
        summary="Delete managed announcement",
        description=(
            "Permanently deletes an announcement belonging to a building "
            "managed by the authenticated manager."
        ),
        tags=["Announcements"],
        responses={
            status.HTTP_204_NO_CONTENT: OpenApiResponse(
                description="Announcement deleted successfully.",
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only managers can manage announcements.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description="The announcement does not exist or is inaccessible.",
            ),
        },
    )
    def delete(
        self,
        request: Request,
        announcement_id: int,
    ) -> Response:
        try:
            delete_announcement(
                manager=request.user,
                announcement_id=announcement_id,
            )
        except AnnouncementNotFoundError:
            return Response(
                {"detail": "Announcement not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(status=status.HTTP_204_NO_CONTENT)
