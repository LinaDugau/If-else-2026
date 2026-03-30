from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("opportunities", "0006_alter_opportunity_required_skills"),
    ]

    operations = [
        migrations.AddField(
            model_name="opportunity",
            name="salary_min",
            field=models.PositiveIntegerField(
                blank=True,
                help_text="Нижняя граница зарплаты, ₽/мес (необязательно)",
                null=True,
            ),
        ),
        migrations.AddField(
            model_name="opportunity",
            name="salary_max",
            field=models.PositiveIntegerField(
                blank=True,
                help_text="Верхняя граница зарплаты, ₽/мес (необязательно)",
                null=True,
            ),
        ),
    ]
