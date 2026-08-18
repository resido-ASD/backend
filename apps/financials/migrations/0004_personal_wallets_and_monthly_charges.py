# Generated manually because the local Python environment is not provisioned;
# equivalent to `python manage.py makemigrations financials`.
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q


def create_wallets_for_existing_users(apps, schema_editor):
    User = apps.get_model("accounts", "User")
    UserWallet = apps.get_model("financials", "UserWallet")
    UserWallet.objects.bulk_create(
        [UserWallet(user_id=user_id) for user_id in User.objects.filter(role__in=("manager", "resident")).values_list("id", flat=True)],
        ignore_conflicts=True,
    )


class Migration(migrations.Migration):
    dependencies = [
        ("financials", "0003_chargepayment_and_more"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="UserWallet",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("balance", models.DecimalField(decimal_places=2, default=0, max_digits=14)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="financial_wallet", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.CreateModel(
            name="UserWalletTransaction",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("transaction_type", models.CharField(choices=[("credit", "Credit"), ("debit", "Debit")], max_length=10)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=14)),
                ("balance_after", models.DecimalField(decimal_places=2, max_digits=14)),
                ("description", models.CharField(blank=True, max_length=255)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("wallet", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="transactions", to="financials.userwallet")),
            ],
            options={"ordering": ("-created_at", "-id")},
        ),
        migrations.AlterField(
            model_name="unitcharge", name="service_cost",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="unit_charges", to="financials.servicecost"),
        ),
        migrations.AlterField(
            model_name="unitcharge", name="payment_method",
            field=models.CharField(choices=[("split_equally", "Split equally among units"), ("requester_charge", "Charge requesting unit"), ("building_wallet", "Building wallet"), ("monthly_charge", "Monthly charge")], max_length=30),
        ),
        migrations.AlterField(
            model_name="chargepayment", name="paid_by",
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="charge_payments", to=settings.AUTH_USER_MODEL),
        ),
        migrations.AddConstraint(model_name="userwallet", constraint=models.CheckConstraint(check=Q(("balance__gte", 0)), name="user_wallet_balance_non_negative")),
        migrations.AddConstraint(model_name="userwallettransaction", constraint=models.CheckConstraint(check=Q(("amount__gt", 0)), name="user_wallet_transaction_amount_positive")),
        migrations.AddConstraint(model_name="userwallettransaction", constraint=models.CheckConstraint(check=Q(("balance_after__gte", 0)), name="user_wallet_transaction_balance_non_negative")),
        migrations.RunPython(create_wallets_for_existing_users, migrations.RunPython.noop),
    ]
