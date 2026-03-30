# Generated manually for TZ: ведущий куратор вместо отдельной роли admin

from django.db import migrations, models


def forwards_migrate_admin_to_lead_curator(apps, schema_editor):
    User = apps.get_model("users", "User")
    User.objects.filter(role="admin").update(role="curator", is_lead_curator=True)


def backwards_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("users", "0004_user_avatar"),
    ]

    operations = [
        migrations.AddField(
            model_name="user",
            name="is_lead_curator",
            field=models.BooleanField(
                default=False,
                help_text="Ведущий куратор (администратор платформы): назначает других кураторов",
            ),
        ),
        migrations.RunPython(forwards_migrate_admin_to_lead_curator, backwards_noop),
        migrations.AlterField(
            model_name="user",
            name="role",
            field=models.CharField(
                choices=[
                    ("student", "Студент"),
                    ("employer", "Работодатель"),
                    ("curator", "Куратор"),
                ],
                default="student",
                max_length=10,
            ),
        ),
    ]
