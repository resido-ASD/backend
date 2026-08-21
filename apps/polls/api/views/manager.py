from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManager
from apps.polls.api.serializers import (
    CreatePollSerializer,
    ManagerPollResultsSerializer,
    ManagerPollSerializer,
)
from apps.polls.exceptions import (
    BuildingNotFoundError,
    InsufficientPollOptionsError,
    InvalidPollOptionError,
    InvalidPollQuestionError,
    InvalidPollTransitionError,
    PollNotFoundError,
)
from apps.polls.selectors import (
    get_poll_for_manager,
    get_poll_results_for_manager,
    list_polls_for_manager,
)
from apps.polls.services import (
    close_poll_for_manager,
    create_poll_for_manager,
)


class ManagerPollCollectionAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="polls_manager_list",
        summary="List managed polls",
        description=(
            "Returns polls belonging only to buildings managed by the "
            "authenticated approved manager."
        ),
        tags=["Polls"],
        responses={
            status.HTTP_200_OK: ManagerPollSerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description=(
                    "Only approved managers can access this endpoint."
                ),
            ),
        },
    )
    def get(self, request: Request) -> Response:
        polls = list_polls_for_manager(manager=request.user)
        serializer = ManagerPollSerializer(polls, many=True)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        operation_id="polls_manager_create",
        summary="Create building poll",
        description=(
            "Creates an open poll with at least two options in a building "
            "managed by the authenticated approved manager."
        ),
        tags=["Polls"],
        request=CreatePollSerializer,
        responses={
            status.HTTP_201_CREATED: ManagerPollSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description="Poll data is invalid.",
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description=(
                    "Only approved managers can access this endpoint."
                ),
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description=(
                    "The building does not exist or is not managed by "
                    "the authenticated manager."
                ),
            ),
        },
    )
    def post(self, request: Request) -> Response:
        input_serializer = CreatePollSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        try:
            poll = create_poll_for_manager(
                manager=request.user,
                building_id=input_serializer.validated_data["building_id"],
                question=input_serializer.validated_data["question"],
                description=input_serializer.validated_data.get(
                    "description",
                    "",
                ),
                has_text_box=input_serializer.validated_data.get(
                    "has_text_box",
                    False,
                ),
                option_texts=input_serializer.validated_data["options"],
            )
        except BuildingNotFoundError:
            return Response(
                {"detail": "Building not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except (
            InsufficientPollOptionsError,
            InvalidPollOptionError,
            InvalidPollQuestionError,
        ) as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        poll = get_poll_for_manager(
            manager=request.user,
            poll_id=poll.id,
        )
        serializer = ManagerPollSerializer(poll)

        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED,
        )


class ManagerPollDetailAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="polls_manager_retrieve",
        summary="Get managed poll",
        description=(
            "Returns a poll only when it belongs to a building managed by "
            "the authenticated approved manager."
        ),
        tags=["Polls"],
        responses={
            status.HTTP_200_OK: ManagerPollSerializer,
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description=(
                    "Only approved managers can access this endpoint."
                ),
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description=(
                    "The poll does not exist or is inaccessible."
                ),
            ),
        },
    )
    def get(
        self,
        request: Request,
        poll_id: int,
    ) -> Response:
        poll = get_poll_for_manager(
            manager=request.user,
            poll_id=poll_id,
        )

        if poll is None:
            return Response(
                {"detail": "Poll not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ManagerPollSerializer(poll)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


class ManagerPollResultsAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="polls_manager_results",
        summary="Get managed poll results",
        description=(
            "Returns aggregate vote counts and percentages for a poll owned "
            "by the authenticated approved manager. Voter identities are "
            "never included."
        ),
        tags=["Polls"],
        responses={
            status.HTTP_200_OK: ManagerPollResultsSerializer,
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description=(
                    "Only approved managers can view poll results."
                ),
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description=(
                    "The poll does not exist or belongs to another manager."
                ),
            ),
        },
    )
    def get(
        self,
        request: Request,
        poll_id: int,
    ) -> Response:
        results = get_poll_results_for_manager(
            manager=request.user,
            poll_id=poll_id,
        )

        if results is None:
            return Response(
                {"detail": "Poll not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ManagerPollResultsSerializer(results)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


class ManagerPollCloseAPIView(APIView):
    permission_classes = (IsManager,)

    @extend_schema(
        operation_id="polls_manager_close",
        summary="Close managed poll",
        description=(
            "Moves an open poll owned by the authenticated approved manager "
            "to the closed status. Closed polls cannot be closed again."
        ),
        tags=["Polls"],
        request=None,
        responses={
            status.HTTP_200_OK: ManagerPollSerializer,
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only approved managers can close polls.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description=(
                    "The poll does not exist or belongs to another manager."
                ),
            ),
            status.HTTP_409_CONFLICT: OpenApiResponse(
                description="The poll is already closed.",
            ),
        },
    )
    def post(
        self,
        request: Request,
        poll_id: int,
    ) -> Response:
        try:
            poll = close_poll_for_manager(
                manager=request.user,
                poll_id=poll_id,
            )
        except PollNotFoundError:
            return Response(
                {"detail": "Poll not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except InvalidPollTransitionError:
            return Response(
                {"detail": "The poll is already closed."},
                status=status.HTTP_409_CONFLICT,
            )

        poll = get_poll_for_manager(
            manager=request.user,
            poll_id=poll.id,
        )
        serializer = ManagerPollSerializer(poll)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )