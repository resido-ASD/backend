from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction


@transaction.atomic
def register_user(
    *,
    first_name: str,
    last_name: str,
    email: str,
    username: str,
    role: str,
    password: str,
) -> AbstractBaseUser:
    User = get_user_model()

    manager_approval_status = None
    if role == User.Role.MANAGER:
        manager_approval_status = User.ManagerApprovalStatus.PENDING

    return User.objects.create_user(
        first_name=first_name,
        last_name=last_name,
        email=email,
        username=username,
        role=role,
        manager_approval_status=manager_approval_status,
        password=password,
    )
