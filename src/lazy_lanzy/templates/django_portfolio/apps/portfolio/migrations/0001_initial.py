"""Initial migration for the portfolio application."""

from __future__ import annotations

from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Article",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("title", models.CharField(max_length=180)),
                ("slug", models.SlugField(max_length=200, unique=True)),
                ("excerpt", models.TextField()),
                ("body", models.TextField()),
                ("tags", models.CharField(blank=True, help_text="Comma-separated tags.", max_length=200)),
                ("reading_minutes", models.PositiveSmallIntegerField(default=4)),
                ("published", models.BooleanField(default=True)),
                ("published_at", models.DateField()),
            ],
            options={"ordering": ["-published_at", "-created_at"]},
        ),
        migrations.CreateModel(
            name="ContactMessage",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("name", models.CharField(max_length=120)),
                ("email", models.EmailField(max_length=254)),
                ("subject", models.CharField(blank=True, max_length=180)),
                ("message", models.TextField()),
                ("is_read", models.BooleanField(default=False)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="Experience",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("role", models.CharField(max_length=140)),
                ("company", models.CharField(max_length=140)),
                ("period", models.CharField(max_length=60)),
                ("location", models.CharField(blank=True, max_length=100)),
                ("summary", models.TextField()),
                ("display_order", models.PositiveIntegerField(default=0)),
            ],
            options={"ordering": ["display_order", "-created_at"]},
        ),
        migrations.CreateModel(
            name="Project",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("title", models.CharField(max_length=140)),
                ("slug", models.SlugField(max_length=160, unique=True)),
                ("tagline", models.CharField(max_length=220)),
                (
                    "category",
                    models.CharField(
                        choices=[
                            ("web", "Web Apps"),
                            ("design", "Design Systems"),
                            ("api", "APIs & Platforms"),
                            ("oss", "Open Source"),
                        ],
                        default="web",
                        max_length=20,
                    ),
                ),
                ("year", models.CharField(default="2026", max_length=10)),
                ("client", models.CharField(blank=True, max_length=120)),
                ("summary", models.TextField()),
                ("challenge", models.TextField(blank=True)),
                ("solution", models.TextField(blank=True)),
                ("impact", models.CharField(blank=True, max_length=180)),
                (
                    "tech_stack",
                    models.CharField(
                        help_text="Comma-separated technologies, e.g. Django, Tailwind CSS, Alpine.js, PostgreSQL",
                        max_length=260,
                    ),
                ),
                (
                    "accent",
                    models.CharField(
                        choices=[
                            ("indigo", "Indigo Glow"),
                            ("emerald", "Emerald Mist"),
                            ("amber", "Warm Amber"),
                            ("rose", "Studio Rose"),
                        ],
                        default="indigo",
                        max_length=20,
                    ),
                ),
                ("live_url", models.URLField(blank=True)),
                ("repo_url", models.URLField(blank=True)),
                ("featured", models.BooleanField(default=True)),
                ("display_order", models.PositiveIntegerField(default=0)),
            ],
            options={"ordering": ["display_order", "-created_at"]},
        ),
        migrations.CreateModel(
            name="SiteProfile",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("full_name", models.CharField(default="[[ project_title ]]", max_length=120)),
                ("role", models.CharField(default="Design Engineer & Full-Stack Builder", max_length=160)),
                (
                    "headline",
                    models.CharField(
                        default="Crafting fast, resilient web products with thoughtful interfaces.",
                        max_length=220,
                    ),
                ),
                (
                    "bio",
                    models.TextField(
                        default=(
                            "I design and engineer server-rendered applications, design systems, and APIs "
                            "focused on clarity, speed, and long-term maintainability."
                        )
                    ),
                ),
                ("availability", models.CharField(default="Available for select projects", max_length=100)),
                ("is_available", models.BooleanField(default=True)),
                ("location", models.CharField(default="Remote · Worldwide", max_length=120)),
                ("email", models.EmailField(default="hello@example.com", max_length=254)),
                ("github_url", models.URLField(blank=True)),
                ("linkedin_url", models.URLField(blank=True)),
                ("x_url", models.URLField(blank=True)),
                ("resume_url", models.URLField(blank=True)),
                ("years_experience", models.CharField(default="6+", max_length=20)),
                ("projects_shipped", models.CharField(default="30+", max_length=20)),
                ("open_source_label", models.CharField(default="12 OSS tools", max_length=40)),
            ],
            options={
                "verbose_name": "Site profile",
                "verbose_name_plural": "Site profile",
            },
        ),
        migrations.CreateModel(
            name="Testimonial",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("author", models.CharField(max_length=120)),
                ("role", models.CharField(max_length=140)),
                ("company", models.CharField(blank=True, max_length=120)),
                ("quote", models.TextField()),
                ("featured", models.BooleanField(default=True)),
                ("display_order", models.PositiveIntegerField(default=0)),
            ],
            options={"ordering": ["display_order", "-created_at"]},
        ),
    ]
