# Generated manually

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("opportunities", "0008_opportunity_salary_min_max"),
    ]

    operations = [
        migrations.AddField(
            model_name="opportunity",
            name="is_closed_by_employer",
            field=models.BooleanField(
                default=False,
                help_text="Работодатель закрыл набор (не показывается в ленте и на карте)",
            ),
        ),
    ]
