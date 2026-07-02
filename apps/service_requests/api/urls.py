from django.urls import path

from apps.service_requests.api.views.worker_tasks import WorkerTaskListAPIView


app_name = "service_requests"

urlpatterns = [
    path(
        "workers/<int:worker_id>/tasks/",
        WorkerTaskListAPIView.as_view(),
        name="worker-tasks",
    ),
]
