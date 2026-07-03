from django.urls import path

from apps.accounts.api.views.login import LoginAPIView
from apps.accounts.api.views.me import CurrentUserAPIView
from apps.accounts.api.views.registration import RegisterAPIView
from apps.accounts.api.views.token import (
    LogoutAPIView,
    RefreshTokenAPIView,
)
from apps.accounts.api.views.workers import WorkerListAPIView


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
    path(
        "me/",
        CurrentUserAPIView.as_view(),
        name="me",
    ),
    path(
        "workers/",
        WorkerListAPIView.as_view(),
        name="workers",
    ),
]