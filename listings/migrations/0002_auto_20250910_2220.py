from django.db import migrations
import os

def create_superuser(apps, schema_editor):
    User = apps.get_model("auth", "User")
    users = User.objects.db_manager(schema_editor.connection.alias)

    username = os.environ.get("DJANGO_SUPERUSER_USERNAME", "admin")
    password = os.environ.get("DJANGO_SUPERUSER_PASSWORD", "adminpass")
    email = os.environ.get("DJANGO_SUPERUSER_EMAIL", "admin@example.com")

    if not users.filter(username=username).exists():
        users.create_superuser(username=username, email=email, password=password)
        print("Superuser created successfully.")
    else:
        print("Superuser already exists. Skipping.")

class Migration(migrations.Migration):

    dependencies = [
        ('home', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(create_superuser),
    ]
