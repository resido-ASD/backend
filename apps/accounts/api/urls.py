from django.urls import path

from apps.accounts.api.views.login import LoginAPIView
from apps.accounts.api.views.registration import RegisterAPIView
from apps.accounts.api.views.token import (
    LogoutAPIView,
    RefreshTokenAPIView,
)


app_name = "accounts"

urlpatterns = [
    path(
        "register/",
        RegisterAPIView.as_view(),
        name="register",
    ),
    path(
        "login/",
        LoginAPIView.as_view(),
        name="login",
    ),
    path(
        "token/refresh/",
        RefreshTokenAPIView.as_view(),
        name="token-refresh",
    ),
    path(
        "logout/",
        LogoutAPIView.as_view(),
        name="logout",
    ),
]