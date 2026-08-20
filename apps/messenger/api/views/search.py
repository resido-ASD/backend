from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from apps.accounts.api.serializers.user import UserSummarySerializer
from apps.messenger.services.search import search_users


class UserSearchAPIView(GenericAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = UserSummarySerializer

    def get(self, request: Request) -> Response:
        users = search_users(
            user=request.user,
            query=request.query_params.get("q", ""),
        )
        output_serializer = self.get_serializer(users, many=True)

        return Response(output_serializer.data)
