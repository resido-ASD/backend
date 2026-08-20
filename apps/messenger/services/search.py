from django.contrib.auth import get_user_model
from django.db.models import Q, QuerySet


def search_users(*, user, query: str) -> QuerySet:
    User = get_user_model()
    normalized_query = query.strip()

    if not normalized_query:
        return User.objects.none()

    return (
        User.objects.filter(is_active=True)
        .exclude(pk=user.pk)
        .filter(
            Q(username__icontains=normalized_query)
            | Q(first_name__icontains=normalized_query)
            | Q(last_name__icontains=normalized_query)
        )
        .order_by("first_name", "last_name", "username")
    )
