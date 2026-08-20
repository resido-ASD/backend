from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        ("financials", "0004_personal_wallets_and_monthly_charges"),
    ]

    operations = [
        migrations.AlterField(
            model_name="servicecost",
            name="payment_method",
            field=models.CharField(
                choices=[
                    ("split_equally", "Split equally among units"),
                    ("requester_charge", "Charge requesting unit"),
                    ("building_wallet", "Building wallet"),
                    ("monthly_charge", "Monthly charge"),
                ],
                max_length=30,
            ),
        ),
    ]
