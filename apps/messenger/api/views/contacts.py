from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.generics import GenericAPIView

from apps.accounts.api.serializers.user import UserSummarySerializer
from apps.messenger.services.contacts import list_contacts


class ContactListAPIView(GenericAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = UserSummarySerializer

    def get(self, request: Request) -> Response:
        contacts = list_contacts(user=request.user)
        output_serializer = self.get_serializer(contacts, many=True)

        return Response(output_serializer.data)
