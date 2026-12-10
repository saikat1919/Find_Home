from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('home', '0006_split_apps'),
    ]

    operations = [
        migrations.AddField(
            model_name='comment',
            name='is_read',
            field=models.BooleanField(default=False),
        ),
    ]
