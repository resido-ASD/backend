from django.urls import path

from apps.accounts.api.views.registration import RegisterAPIView


app_name = "accounts"

urlpatterns = [
    path(
        "register/",
        RegisterAPIView.as_view(),
        name="register",
    ),
]