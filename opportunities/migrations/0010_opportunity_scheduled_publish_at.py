# Generated manually

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("opportunities", "0009_opportunity_is_closed_by_employer"),
    ]

    operations = [
        migrations.AddField(
            model_name="opportunity",
            name="scheduled_publish_at",
            field=models.DateTimeField(
                blank=True,
                help_text="Публикация на витрине не раньше этого момента (по часовому поясу сервера)",
                null=True,
            ),
        ),
    ]
