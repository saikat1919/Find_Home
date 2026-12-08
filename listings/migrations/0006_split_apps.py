from django.db import migrations


def relabel(apps, schema_editor, reverse=False):
    types = apps.get_model('contenttypes', 'ContentType').objects.using(schema_editor.connection.alias)
    for model, app in [('userprofile', 'accounts'), ('chatmessage', 'chat')]:
        old, new = (app, 'home') if reverse else ('home', app)
        types.filter(model=model, app_label=old).update(app_label=new)


def restore_labels(apps, schema_editor):
    relabel(apps, schema_editor, reverse=True)


class Migration(migrations.Migration):
    dependencies = [
        ('home', '0005_listing_room_counts'),
        ('contenttypes', '0002_remove_content_type_name'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(state_operations=[
            migrations.DeleteModel(name='ChatMessage'),
            migrations.DeleteModel(name='UserProfile'),
        ]),
        migrations.RunPython(relabel, restore_labels),
    ]
