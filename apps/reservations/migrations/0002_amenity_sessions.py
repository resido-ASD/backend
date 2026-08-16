import django.db.models.deletion
from django.db import migrations, models


def create_sessions_for_existing_reservations(apps, schema_editor):
    AmenitySession = apps.get_model("reservations", "AmenitySession")
    Reservation = apps.get_model("reservations", "Reservation")

    for reservation in Reservation.objects.all().iterator():
        session, _ = AmenitySession.objects.get_or_create(
            amenity_id=reservation.amenity_id,
            start_time=reservation.start_time,
            end_time=reservation.end_time,
        )
        reservation.session_id = session.id
        reservation.save(update_fields=("session",))


class Migration(migrations.Migration):

    dependencies = [
        ("reservations", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="AmenitySession",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("start_time", models.DateTimeField()),
                ("end_time", models.DateTimeField()),
                (
                    "status",
                    models.CharField(
                        choices=[("active", "Active"), ("inactive", "Inactive")],
                        default="active",
                        max_length=20,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "amenity",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="sessions",
                        to="reservations.amenity",
                    ),
                ),
            ],
            options={
                "ordering": ("start_time",),
                "indexes": [
                    models.Index(
                        fields=["amenity", "status", "start_time"],
                        name="session_am_status_start_idx",
                    ),
                ],
                "constraints": [
                    models.UniqueConstraint(
                        fields=("amenity", "start_time", "end_time"),
                        name="unique_session_time_per_amenity",
                    ),
                    models.CheckConstraint(
                        check=models.Q(("end_time__gt", models.F("start_time"))),
                        name="amenity_session_end_after_start",
                    ),
                ],
            },
        ),
        migrations.AddField(
            model_name="reservation",
            name="session",
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name="reservations",
                to="reservations.amenitysession",
            ),
        ),
        migrations.RunPython(
            create_sessions_for_existing_reservations,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name="reservation",
            name="session",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name="reservations",
                to="reservations.amenitysession",
            ),
        ),
        migrations.AddIndex(
            model_name="reservation",
            index=models.Index(
                fields=["session", "status"],
                name="reserv_session_status_idx",
            ),
        ),
    ]
