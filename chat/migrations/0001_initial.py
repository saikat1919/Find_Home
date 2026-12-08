
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("home", "0006_split_apps"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(state_operations=[
            migrations.CreateModel(
                name="ChatMessage",
                fields=[
                    (
                        "id",
                        models.BigAutoField(
                            auto_created=True,
                            primary_key=True,
                            serialize=False,
                            verbose_name="ID",
                        ),
                    ),
                    ("message", models.TextField()),
                    ("timestamp", models.DateTimeField(auto_now_add=True)),
                    ("is_read", models.BooleanField(default=False)),
                    (
                        "listing",
                        models.ForeignKey(
                            on_delete=django.db.models.deletion.CASCADE,
                            to="home.houselisting",
                        ),
                    ),
                    (
                        "receiver",
                        models.ForeignKey(
                            on_delete=django.db.models.deletion.CASCADE,
                            related_name="received_messages",
                            to=settings.AUTH_USER_MODEL,
                        ),
                    ),
                    (
                        "sender",
                        models.ForeignKey(
                            on_delete=django.db.models.deletion.CASCADE,
                            related_name="sent_messages",
                            to=settings.AUTH_USER_MODEL,
                        ),
                    ),
                ],
                options={
                    "db_table": "home_chatmessage",
                    "ordering": ["timestamp"],
                },
            ),
        ]),
    ]
