"""Django admin configuration for the portfolio models."""

from __future__ import annotations

from django.contrib import admin

from apps.portfolio.models import (
    Article,
    ContactMessage,
    Experience,
    Project,
    SiteProfile,
    Testimonial,
)


@admin.register(SiteProfile)
class SiteProfileAdmin(admin.ModelAdmin):
    list_display = ("full_name", "role", "availability", "is_available", "updated_at")


@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "year", "featured", "display_order")
    list_filter = ("category", "featured", "accent")
    search_fields = ("title", "tagline", "summary", "tech_stack")
    prepopulated_fields = {"slug": ("title",)}
    ordering = ("display_order", "-created_at")


@admin.register(Experience)
class ExperienceAdmin(admin.ModelAdmin):
    list_display = ("role", "company", "period", "location", "display_order")
    ordering = ("display_order",)


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ("title", "published", "published_at", "reading_minutes")
    list_filter = ("published",)
    search_fields = ("title", "excerpt", "body", "tags")
    prepopulated_fields = {"slug": ("title",)}


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ("author", "role", "company", "featured", "display_order")
    list_filter = ("featured",)


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "subject", "is_read", "created_at")
    list_filter = ("is_read", "created_at")
    search_fields = ("name", "email", "subject", "message")
    readonly_fields = ("name", "email", "subject", "message", "created_at", "updated_at")
