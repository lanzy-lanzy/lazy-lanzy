import uuid

from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("accounts", "0001_dashboard_roles"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="DashboardLayout",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True, primary_key=True, serialize=False, verbose_name="ID"
                    ),
                ),
                ("page", models.SlugField(max_length=64)),
                ("scope", models.CharField(max_length=96)),
                (
                    "owner",
                    models.ForeignKey(
                        null=True, on_delete=models.CASCADE, to=settings.AUTH_USER_MODEL
                    ),
                ),
                ("layout", models.JSONField()),
                ("revision", models.UUIDField(default=uuid.uuid4, editable=False)),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("scope", "page"), name="unique_dashboard_layout"
                    )
                ]
            },
        )
    ]
