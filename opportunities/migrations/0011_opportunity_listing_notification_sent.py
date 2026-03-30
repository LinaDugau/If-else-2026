from django.db import migrations, models
from django.db.models import Q
from django.utils import timezone


def set_listing_notification_sent_for_existing(apps, schema_editor):
    Opportunity = apps.get_model("opportunities", "Opportunity")
    now = timezone.now()
    # Уже на витрине или без отложенной даты — считаем, что рассылка не нужна повторно
    Opportunity.objects.filter(
        Q(scheduled_publish_at__isnull=True) | Q(scheduled_publish_at__lte=now)
    ).update(listing_notification_sent=True)


class Migration(migrations.Migration):

    dependencies = [
        ("opportunities", "0010_opportunity_scheduled_publish_at"),
    ]

    operations = [
        migrations.AddField(
            model_name="opportunity",
            name="listing_notification_sent",
            field=models.BooleanField(
                default=False,
                help_text="Уведомления студентам о выходе на витрину уже отправлены (в т.ч. для запланированных)",
            ),
        ),
        migrations.RunPython(set_listing_notification_sent_for_existing, migrations.RunPython.noop),
    ]
