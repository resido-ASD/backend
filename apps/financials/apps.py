from django.apps import AppConfig


class FinancialsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.financials"

    def ready(self):
        from apps.financials import signals  # noqa: F401
    verbose_name = "Financial management"
