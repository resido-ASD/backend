# Generated manually to keep the submitted schema migration reproducible.
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("service_requests", "0004_workreport")]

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
                    ("closed", "Closed"),
                ],
                default="ready",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="workreport",
            name="closed_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="workreport",
            name="updated_at",
            field=models.DateTimeField(auto_now=True),
        ),
    ]
