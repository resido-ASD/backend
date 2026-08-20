from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("service_requests", "0004_workreport"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="workreport",
            name="status",
            field=models.CharField(
                choices=[
                    ("ready", "Ready"),
                    ("in_progress", "In Progress"),
                    ("pending", "Pending"),
                    ("done", "Done"),
                ],
                default="ready",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="workreport",
            name="updated_at",
            field=models.DateTimeField(auto_now=True),
        ),
        migrations.AddField(
            model_name="workreport",
            name="closed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="workreport",
            name="closed_by",
            field=models.ForeignKey(
                blank=True,
                limit_choices_to={"role": "manager"},
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="closed_work_reports",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
