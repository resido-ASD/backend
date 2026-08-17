from django.urls import path

from apps.buildings.api.views import RegistrationBuildingOptionsAPIView

app_name = "buildings"

urlpatterns = [
    path(
        "registration-options/",
        RegistrationBuildingOptionsAPIView.as_view(),
        name="registration-options",
    ),
]
