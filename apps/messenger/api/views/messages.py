from rest_framework import status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.messenger.api.serializers import (
    MessageCreateSerializer,
    MessageSerializer,
)
from apps.messenger.services.conversations import (
    list_conversation_messages,
    send_message,
)


class ConversationMessageListCreateAPIView(GenericAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = MessageCreateSerializer

    def get(self, request: Request, conversation_id: int) -> Response:
        messages = list_conversation_messages(
            user=request.user,
            conversation_id=conversation_id,
        )
        output_serializer = MessageSerializer(messages, many=True)
        return Response(output_serializer.data)

    def post(self, request: Request, conversation_id: int) -> Response:
        input_serializer = self.get_serializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        message = send_message(
            user=request.user,
            conversation_id=conversation_id,
            text=input_serializer.validated_data["text"],
        )
        output_serializer = MessageSerializer(instance=message)

        return Response(
            output_serializer.data,
            status=status.HTTP_201_CREATED,
        )
