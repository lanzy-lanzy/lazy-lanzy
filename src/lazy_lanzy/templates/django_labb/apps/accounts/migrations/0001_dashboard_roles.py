"""Reserve dashboard groups without granting access to pre-existing groups."""

from django.db import migrations


def seed_roles(apps, schema_editor):
    db = schema_editor.connection.alias
    groups = apps.get_model("auth", "Group").objects.using(db)
    permissions = apps.get_model("auth", "Permission").objects.using(db)
    types = apps.get_model("contenttypes", "ContentType").objects.using(db)
    user, _ = types.get_or_create(app_label="auth", model="user")

    def permission(code, name):
        return permissions.create(content_type=user, codename=code, name=name)

    analytics = permission("view_dashboard_analytics", "Can view dashboard analytics")
    manage = permission("manage_dashboard_users", "Can manage dashboard users")
    groups.create(name="Dashboard Viewer")
    groups.create(name="Dashboard Analyst").permissions.add(analytics)
    groups.create(name="Dashboard Manager").permissions.add(analytics, manage)


class Migration(migrations.Migration):
    dependencies = [("auth", "0012_alter_user_first_name_max_length")]
    operations = [migrations.RunPython(seed_roles)]
