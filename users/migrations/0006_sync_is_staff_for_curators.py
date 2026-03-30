# Синхронизация is_staff: только ведущий куратор и суперпользователи

from django.db import migrations


def sync_staff(apps, schema_editor):
    User = apps.get_model("users", "User")
    for u in User.objects.all():
        if u.is_superuser:
            if not u.is_staff:
                User.objects.filter(pk=u.pk).update(is_staff=True)
            continue
        if u.role == "curator" and u.is_lead_curator:
            User.objects.filter(pk=u.pk).update(is_staff=True)
        else:
            User.objects.filter(pk=u.pk).update(is_staff=False)


def backwards_noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("users", "0005_user_is_lead_curator_remove_admin_role"),
    ]

    operations = [
        migrations.RunPython(sync_staff, backwards_noop),
    ]
