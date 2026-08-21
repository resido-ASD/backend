from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsResident
from apps.polls.api.serializers import (
    CastVoteSerializer,
    ResidentPollSerializer,
    ResidentVoteSerializer,
)
from apps.polls.exceptions import (
    DuplicateVoteError,
    InvalidPollOptionSelectionError,
    InvalidTextResponseError,
    PollClosedError,
    PollNotFoundError,
)
from apps.polls.selectors import (
    get_poll_for_resident,
    list_polls_for_resident,
)
from apps.polls.services import cast_vote


class ResidentPollFeedAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="polls_resident_feed",
        summary="List resident polls",
        description=(
            "Returns polls only from buildings where the authenticated "
            "resident currently has an active residency."
        ),
        tags=["Polls"],
        responses={
            status.HTTP_200_OK: ResidentPollSerializer(many=True),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only residents can view the poll feed.",
            ),
        },
    )
    def get(self, request: Request) -> Response:
        polls = list_polls_for_resident(
            resident=request.user,
        )
        serializer = ResidentPollSerializer(
            polls,
            many=True,
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


class ResidentPollDetailAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="polls_resident_retrieve",
        summary="Get resident poll",
        description=(
            "Returns a poll only when the authenticated resident has an "
            "active residency in its building."
        ),
        tags=["Polls"],
        responses={
            status.HTTP_200_OK: ResidentPollSerializer,
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only residents can view resident polls.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description=(
                    "The poll does not exist or belongs to an inaccessible "
                    "building."
                ),
            ),
        },
    )
    def get(
        self,
        request: Request,
        poll_id: int,
    ) -> Response:
        poll = get_poll_for_resident(
            resident=request.user,
            poll_id=poll_id,
        )

        if poll is None:
            return Response(
                {"detail": "Poll not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = ResidentPollSerializer(poll)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


class ResidentPollVoteAPIView(APIView):
    permission_classes = (IsResident,)

    @extend_schema(
        operation_id="polls_resident_vote",
        summary="Vote in poll",
        description=(
            "Registers exactly one vote for the authenticated resident in "
            "an accessible open poll."
        ),
        tags=["Polls"],
        request=CastVoteSerializer,
        responses={
            status.HTTP_201_CREATED: ResidentVoteSerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description=(
                    "The selected option is invalid or the text response "
                    "is not allowed."
                ),
            ),
            status.HTTP_401_UNAUTHORIZED: OpenApiResponse(
                description="Authentication credentials are invalid.",
            ),
            status.HTTP_403_FORBIDDEN: OpenApiResponse(
                description="Only residents can vote.",
            ),
            status.HTTP_404_NOT_FOUND: OpenApiResponse(
                description=(
                    "The poll does not exist or belongs to an inaccessible "
                    "building."
                ),
            ),
            status.HTTP_409_CONFLICT: OpenApiResponse(
                description=(
                    "The poll is closed or the resident has already voted."
                ),
            ),
        },
    )
    def post(
        self,
        request: Request,
        poll_id: int,
    ) -> Response:
        input_serializer = CastVoteSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        try:
            vote = cast_vote(
                resident=request.user,
                poll_id=poll_id,
                option_id=input_serializer.validated_data["option_id"],
                text_response=input_serializer.validated_data.get(
                    "text_response",
                    "",
                ),
            )
        except PollNotFoundError:
            return Response(
                {"detail": "Poll not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except InvalidPollOptionSelectionError:
            return Response(
                {
                    "detail": (
                        "The selected option does not belong to this poll."
                    ),
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        except InvalidTextResponseError:
            return Response(
                {"detail": "This poll does not accept a text response."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except PollClosedError:
            return Response(
                {"detail": "Closed polls cannot accept votes."},
                status=status.HTTP_409_CONFLICT,
            )
        except DuplicateVoteError:
            return Response(
                {"detail": "You have already voted in this poll."},
                status=status.HTTP_409_CONFLICT,
            )

        serializer = ResidentVoteSerializer(vote)

        return Response(
            serializer.data,
            status=status.HTTP_201_CREATED,
        )