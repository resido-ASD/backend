from rest_framework import status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.messenger.api.serializers import (
    ConversationCreateSerializer,
    ConversationSerializer,
    MarkReadResponseSerializer,
)
from apps.messenger.services.conversations import (
    get_or_create_conversation,
    list_user_conversations,
    mark_conversation_messages_read,
)


class ConversationListCreateAPIView(GenericAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = ConversationCreateSerializer

    def get(self, request: Request) -> Response:
        conversations = list_user_conversations(user=request.user)
        output_serializer = ConversationSerializer(
            conversations,
            many=True,
            context={"request": request},
        )
        return Response(output_serializer.data)

    def post(self, request: Request) -> Response:
        input_serializer = self.get_serializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        conversation = get_or_create_conversation(
            user=request.user,
            participant_id=input_serializer.validated_data["participant_id"],
        )
        output_serializer = ConversationSerializer(
            instance=conversation,
            context={"request": request},
        )

        return Response(
            output_serializer.data,
            status=status.HTTP_200_OK,
        )


class ConversationMarkReadAPIView(GenericAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = MarkReadResponseSerializer

    def post(self, request: Request, conversation_id: int) -> Response:
        marked_count = mark_conversation_messages_read(
            user=request.user,
            conversation_id=conversation_id,
        )
        return Response(
            {"marked_count": marked_count},
            status=status.HTTP_200_OK,
        )
