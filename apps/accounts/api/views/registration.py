from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.serializers.registration import RegisterSerializer
from apps.accounts.api.serializers.user import UserSummarySerializer
from apps.accounts.services.registration import register_user


class RegisterAPIView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    @extend_schema(
        operation_id="auth_register",
        summary="Register user",
        description=(
            "Creates a new resident, manager, or service worker account."
        ),
        tags=["Authentication"],
        auth=[],
        request=RegisterSerializer,
        responses={
            status.HTTP_201_CREATED: UserSummarySerializer,
            status.HTTP_400_BAD_REQUEST: OpenApiResponse(
                description="Registration data is invalid.",
            ),
        },
    )
    def post(self, request: Request) -> Response:
        input_serializer = RegisterSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        validated_data = input_serializer.validated_data

        user = register_user(
            first_name=validated_data["first_name"],
            last_name=validated_data["last_name"],
            email=validated_data["email"],
            username=validated_data["username"],
            role=validated_data["role"],
            password=validated_data["password"],
        )

        output_serializer = UserSummarySerializer(instance=user)

        return Response(
            data=output_serializer.data,
            status=status.HTTP_201_CREATED,
        )
