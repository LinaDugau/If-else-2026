# Generated manually

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("messaging", "0002_employer_direct_kind"),
    ]

    operations = [
        migrations.AddField(
            model_name="messagethread",
            name="referral_vacancy_link_sent",
            field=models.BooleanField(
                default=False,
                help_text="Авто-сообщение со ссылкой на вакансию уже отправлено после ответа работодателя",
            ),
        ),
    ]
