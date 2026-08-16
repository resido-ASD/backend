from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver

from apps.financials.models import UserWallet


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_personal_wallet(sender, instance, created, **kwargs):
    """Every newly registered manager/resident starts with a zero wallet."""
    if created and instance.role in {"manager", "resident"}:
        UserWallet.objects.get_or_create(user=instance)
