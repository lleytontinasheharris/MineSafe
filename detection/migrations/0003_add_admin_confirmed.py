from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('detection', '0002_scanlog_boots_confidence_scanlog_gloves_confidence_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='scanlog',
            name='admin_confirmed',
            field=models.BooleanField(
                default=False,
                help_text='True when admin confirmed the system decision without overriding',
            ),
        ),
        migrations.AddField(
            model_name='scanlog',
            name='admin_confirmed_by',
            field=models.ForeignKey(
                blank=True,
                help_text='Admin who confirmed the system decision',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='confirmations_made',
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]