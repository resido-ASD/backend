from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.api.serializers.login import (
    LoginResponseSerializer,
    LoginSerializer,
)
from apps.accounts.exceptions import (
    InactiveAccountError,
    InvalidCredentialsError,
)
from apps.accounts.services.authentication import login_user


class LoginAPIView(APIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)

    def post(self, request: Request) -> Response:
        input_serializer = LoginSerializer(data=request.data)
        input_serializer.is_valid(raise_exception=True)

        try:
            login_result = login_user(
                username=input_serializer.validated_data["username"],
                password=input_serializer.validated_data["password"],
            )
        except InvalidCredentialsError:
            return Response(
                data={
                    "detail": "Invalid username or password.",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )
        except InactiveAccountError:
            return Response(
                data={
                    "detail": "This account is inactive.",
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        output_serializer = LoginResponseSerializer(
            instance={
                "access": login_result.access,
                "refresh": login_result.refresh,
                "user": login_result.user,
            }
        )

        return Response(
            data=output_serializer.data,
            status=status.HTTP_200_OK,
        )