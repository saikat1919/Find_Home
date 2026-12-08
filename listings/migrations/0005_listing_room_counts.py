
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("home", "0004_alter_houseimage_image"),
    ]

    operations = [
        migrations.AddField(
            model_name="houselisting",
            name="balconies",
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="houselisting",
            name="bathrooms",
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="houselisting",
            name="bedrooms",
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="houselisting",
            name="dining_rooms",
            field=models.PositiveSmallIntegerField(blank=True, null=True),
        ),
    ]
