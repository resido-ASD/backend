from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.db.models import QuerySet


def get_current_user(*, user: AbstractBaseUser) -> AbstractBaseUser:
    return user


def list_service_workers() -> QuerySet:
    User = get_user_model()

    return User.objects.filter(
        role=User.Role.SERVICE_WORKER,
        is_active=True,
    ).order_by("first_name", "last_name", "username")
