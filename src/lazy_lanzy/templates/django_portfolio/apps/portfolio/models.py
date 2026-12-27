"""Database models for the [[ project_title ]] portfolio."""

from __future__ import annotations

from django.db import models

from apps.common.models import TimeStampedModel


class SiteProfile(TimeStampedModel):
    """Editable owner/studio profile rendered in the hero and footer."""

    full_name = models.CharField(max_length=120, default="[[ project_title ]]")
    role = models.CharField(max_length=160, default="Design Engineer & Full-Stack Builder")
    headline = models.CharField(
        max_length=220,
        default="Crafting fast, resilient web products with thoughtful interfaces.",
    )
    bio = models.TextField(
        default=(
            "I design and engineer server-rendered applications, design systems, and APIs "
            "focused on clarity, speed, and long-term maintainability."
        )
    )
    availability = models.CharField(max_length=100, default="Available for select projects")
    is_available = models.BooleanField(default=True)
    location = models.CharField(max_length=120, default="Remote · Worldwide")
    email = models.EmailField(default="hello@example.com")
    github_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)
    x_url = models.URLField(blank=True)
    resume_url = models.URLField(blank=True)
    years_experience = models.CharField(max_length=20, default="6+")
    projects_shipped = models.CharField(max_length=20, default="30+")
    open_source_label = models.CharField(max_length=40, default="12 OSS tools")

    class Meta:
        verbose_name = "Site profile"
        verbose_name_plural = "Site profile"

    def __str__(self) -> str:
        return self.full_name


class Project(TimeStampedModel):
    """Portfolio case study or shipped product."""

    CATEGORY_WEB = "web"
    CATEGORY_DESIGN = "design"
    CATEGORY_API = "api"
    CATEGORY_OSS = "oss"
    CATEGORY_CHOICES = [
        (CATEGORY_WEB, "Web Apps"),
        (CATEGORY_DESIGN, "Design Systems"),
        (CATEGORY_API, "APIs & Platforms"),
        (CATEGORY_OSS, "Open Source"),
    ]

    ACCENT_CHOICES = [
        ("indigo", "Indigo Glow"),
        ("emerald", "Emerald Mist"),
        ("amber", "Warm Amber"),
        ("rose", "Studio Rose"),
    ]

    title = models.CharField(max_length=140)
    slug = models.SlugField(max_length=160, unique=True)
    tagline = models.CharField(max_length=220)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default=CATEGORY_WEB)
    year = models.CharField(max_length=10, default="2026")
    client = models.CharField(max_length=120, blank=True)
    summary = models.TextField()
    challenge = models.TextField(blank=True)
    solution = models.TextField(blank=True)
    impact = models.CharField(max_length=180, blank=True)
    tech_stack = models.CharField(
        max_length=260,
        help_text="Comma-separated technologies, e.g. Django, Tailwind CSS, Alpine.js, PostgreSQL",
    )
    accent = models.CharField(max_length=20, choices=ACCENT_CHOICES, default="indigo")
    live_url = models.URLField(blank=True)
    repo_url = models.URLField(blank=True)
    featured = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "-created_at"]

    def __str__(self) -> str:
        return self.title

    @property
    def stack_list(self) -> list[str]:
        return [item.strip() for item in self.tech_stack.split(",") if item.strip()]


class Experience(TimeStampedModel):
    """Career or studio milestone displayed in the timeline."""

    role = models.CharField(max_length=140)
    company = models.CharField(max_length=140)
    period = models.CharField(max_length=60)
    location = models.CharField(max_length=100, blank=True)
    summary = models.TextField()
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "-created_at"]

    def __str__(self) -> str:
        return f"{self.role} · {self.company}"


class Article(TimeStampedModel):
    """Long-form note, case study, or engineering essay."""

    title = models.CharField(max_length=180)
    slug = models.SlugField(max_length=200, unique=True)
    excerpt = models.TextField()
    body = models.TextField()
    tags = models.CharField(max_length=200, blank=True, help_text="Comma-separated tags.")
    reading_minutes = models.PositiveSmallIntegerField(default=4)
    published = models.BooleanField(default=True)
    published_at = models.DateField()

    class Meta:
        ordering = ["-published_at", "-created_at"]

    def __str__(self) -> str:
        return self.title

    @property
    def tag_list(self) -> list[str]:
        return [item.strip() for item in self.tags.split(",") if item.strip()]


class Testimonial(TimeStampedModel):
    """Client or collaborator endorsement."""

    author = models.CharField(max_length=120)
    role = models.CharField(max_length=140)
    company = models.CharField(max_length=120, blank=True)
    quote = models.TextField()
    featured = models.BooleanField(default=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["display_order", "-created_at"]

    def __str__(self) -> str:
        return f"{self.author} ({self.company})" if self.company else self.author


class ContactMessage(TimeStampedModel):
    """Inbound inquiry submitted via the portfolio contact form."""

    name = models.CharField(max_length=120)
    email = models.EmailField()
    subject = models.CharField(max_length=180, blank=True)
    message = models.TextField()
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.name} <{self.email}>"
