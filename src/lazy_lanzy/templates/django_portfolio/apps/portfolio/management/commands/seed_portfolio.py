"""Idempotent management command to seed realistic portfolio showcase content."""

from __future__ import annotations

from datetime import date

from django.core.management.base import BaseCommand

from apps.portfolio.models import (
    Article,
    Experience,
    Project,
    SiteProfile,
    Testimonial,
)


class Command(BaseCommand):
    help = "Populate starter profile, case studies, timeline, writing, and testimonials."

    def handle(self, *args, **options) -> None:
        if not SiteProfile.objects.exists():
            SiteProfile.objects.create(
                full_name="[[ project_title ]]",
                role="Design Engineer & Full-Stack Builder",
                headline="Crafting fast, resilient web products with thoughtful interfaces.",
                bio=(
                    "I partner with founders and engineering teams to ship server-rendered "
                    "Django platforms, cohesive design systems, and developer tools built to last."
                ),
                availability="Available for Q2 projects",
                is_available=True,
                location="Remote · Worldwide",
                email="hello@example.com",
                github_url="https://github.com/",
                linkedin_url="https://linkedin.com/",
                years_experience="7+",
                projects_shipped="34",
                open_source_label="14 OSS tools",
            )

        sample_projects = [
            {
                "slug": "meridian-commerce-ops",
                "title": "Meridian Commerce Ops",
                "tagline": "Real-time inventory and fulfillment hub for multi-warehouse teams.",
                "category": Project.CATEGORY_WEB,
                "year": "2026",
                "client": "Meridian Supply",
                "summary": (
                    "Replaced three legacy spreadsheets with a server-rendered Django workspace "
                    "featuring instant search, keyboard-first modal "
                    "edits, and audit-safe CSV exports."
                ),
                "challenge": (
                    "Warehouse leads lost hours every week reconciling stock transfers across "
                    "disconnected tools with slow page reloads and inconsistent permissions."
                ),
                "solution": (
                    "Designed a clean Django + Unpoly + Alpine.js architecture with scoped "
                    "role permissions, optimistic inline filters, and zero SPA bundle overhead."
                ),
                "impact": "Cut daily reconciliation time by 62% across 4 regional hubs.",
                "tech_stack": "Django 5, Tailwind CSS, Alpine.js, Unpoly, PostgreSQL",
                "accent": "indigo",
                "live_url": "https://example.com/meridian",
                "repo_url": "https://github.com/example/meridian",
                "featured": True,
                "display_order": 1,
            },
            {
                "slug": "atelier-design-tokens",
                "title": "Atelier UI System",
                "tagline": "Tokenized light/dark component kit for high-density web apps.",
                "category": Project.CATEGORY_DESIGN,
                "year": "2025",
                "client": "Atelier Labs",
                "summary": (
                    "Unified 42 product screens under one accessible semantic token architecture "
                    "with WCAG AA contrast guarantees and zero-flash theme persistence."
                ),
                "challenge": (
                    "Four product squads had drifted into incompatible button, table, and modal "
                    "patterns that broke keyboard focus and dark mode contrast."
                ),
                "solution": (
                    "Built composable Cotton components over Tailwind CSS 4 semantic variables, "
                    "paired with automated accessibility checks and living documentation."
                ),
                "impact": "Adopted across 4 teams in 6 weeks with 48% less custom CSS.",
                "tech_stack": "Tailwind CSS 4, daisyUI, Django Cotton, CSS Tokens",
                "accent": "emerald",
                "live_url": "https://example.com/atelier",
                "repo_url": "https://github.com/example/atelier",
                "featured": True,
                "display_order": 2,
            },
            {
                "slug": "beacon-telemetry-api",
                "title": "Beacon Telemetry API",
                "tagline": "High-throughput webhook ingestion and OpenAPI platform.",
                "category": Project.CATEGORY_API,
                "year": "2025",
                "client": "Beacon Cloud",
                "summary": (
                    "Engineered a versioned REST API with strict schema contracts, JWT auth, "
                    "idempotent event replay, and interactive Swagger/ReDoc documentation."
                ),
                "challenge": (
                    "Partner integrations suffered from undocumented payload changes and noisy "
                    "error responses that slowed onboarding."
                ),
                "solution": (
                    "Standardized versioned endpoints with DRF, drf-spectacular OpenAPI schemas, "
                    "and consistent JSON error envelopes tested via automated contract suites."
                ),
                "impact": "Reduced partner integration onboarding from 2 weeks to 2 days.",
                "tech_stack": "Django, DRF, OpenAPI 3, JWT, Pytest",
                "accent": "amber",
                "live_url": "https://example.com/beacon",
                "repo_url": "",
                "featured": True,
                "display_order": 3,
            },
            {
                "slug": "forge-cli-toolkit",
                "title": "Forge CLI Toolkit",
                "tagline": "Open-source scaffolding and health-check CLI for Python teams.",
                "category": Project.CATEGORY_OSS,
                "year": "2026",
                "client": "Open Source",
                "summary": (
                    "A fast, zero-bloat terminal utility for generating documented starters, "
                    "validating security defaults, and refreshing AI coding guides safely."
                ),
                "challenge": (
                    "Starter templates quickly went stale and overwrote "
                    "developer notes during upgrades."
                ),
                "solution": (
                    "Implemented marker-based documentation refreshes, atomic staging commits, "
                    "and an accessible keyboard-driven terminal UX."
                ),
                "impact": "1,400+ stars and used daily by independent Django studios.",
                "tech_stack": "Python 3.12, Typer, Rich, Jinja2, Pytest",
                "accent": "rose",
                "live_url": "",
                "repo_url": "https://github.com/example/forge-cli",
                "featured": True,
                "display_order": 4,
            },
        ]
        for item in sample_projects:
            Project.objects.get_or_create(slug=item["slug"], defaults=item)

        sample_experience = [
            {
                "role": "Principal Design Engineer",
                "company": "Northstar Digital",
                "period": "2024 — Present",
                "location": "Remote",
                "summary": (
                    "Leading frontend architecture, Django design "
                    "systems, and developer experience "
                    "for B2B operations products."
                ),
                "display_order": 1,
            },
            {
                "role": "Senior Full-Stack Engineer",
                "company": "Kestrel Systems",
                "period": "2021 — 2024",
                "location": "San Francisco / Remote",
                "summary": (
                    "Built core customer portals, versioned REST APIs, and automated testing "
                    "pipelines serving 80k+ monthly active users."
                ),
                "display_order": 2,
            },
            {
                "role": "Product Engineer",
                "company": "Studio Alder",
                "period": "2019 — 2021",
                "location": "Portland, OR",
                "summary": (
                    "Designed and shipped editorial web applications, marketing sites, and "
                    "interactive brand experiences for early-stage teams."
                ),
                "display_order": 3,
            },
        ]
        for exp in sample_experience:
            Experience.objects.get_or_create(
                role=exp["role"], company=exp["company"], defaults=exp
            )

        sample_articles = [
            {
                "slug": "server-rendered-clarity-with-unpoly-and-alpine",
                "title": "Server-Rendered Clarity with Django, Unpoly, and Alpine.js",
                "excerpt": (
                    "How progressive enhancement delivers instant modals, inline filters, and "
                    "resilient forms without maintaining a parallel frontend state tree."
                ),
                "body": (
                    "Modern web applications do not always need a heavy client-side router to "
                    "feel crisp and responsive. By pairing Django Templates with Unpoly for "
                    "targeted fragment swaps and Alpine.js for local UI state, teams keep a "
                    "single source of truth on the server.\n\n"
                    "Every route continues to work on a direct URL visit, browser history stays "
                    "predictable, and authorization checks remain enforced in one place."
                ),
                "tags": "Django, Unpoly, Alpine.js, Architecture",
                "reading_minutes": 5,
                "published": True,
                "published_at": date(2026, 11, 14),
            },
            {
                "slug": "designing-accessible-dark-and-light-token-systems",
                "title": "Designing Accessible Dark & Light Token Systems",
                "excerpt": (
                    "Practical rules for hairline borders, semantic surfaces, and pre-paint "
                    "theme scripts that eliminate flash-of-wrong-theme."
                ),
                "body": (
                    "Great dark mode is never an inverted light palette. Start with three "
                    "disciplined surface elevations, pair them with semantic ink and muted ink "
                    "tokens, and verify contrast in both themes before picking accent colors.\n\n"
                    "Running a tiny synchronous theme-init script in the document head ensures "
                    "returning visitors never see a jarring white flash on reload."
                ),
                "tags": "Design Systems, CSS, Accessibility",
                "reading_minutes": 4,
                "published": True,
                "published_at": date(2026, 9, 28),
            },
        ]
        for art in sample_articles:
            Article.objects.get_or_create(slug=art["slug"], defaults=art)

        sample_testimonials = [
            {
                "author": "Elena Vance",
                "role": "VP of Product",
                "company": "Meridian Supply",
                "quote": (
                    "Rare combination of visual taste and backend rigor. Delivered our operations "
                    "portal ahead of schedule and our team loved using it from day one."
                ),
                "featured": True,
                "display_order": 1,
            },
            {
                "author": "Marcus Chen",
                "role": "Staff Engineer",
                "company": "Atelier Labs",
                "quote": (
                    "The component system and documentation elevated every squad. Zero bloat, "
                    "clean Django idioms, and effortless dark-mode support."
                ),
                "featured": True,
                "display_order": 2,
            },
        ]
        for test in sample_testimonials:
            Testimonial.objects.get_or_create(
                author=test["author"], company=test["company"], defaults=test
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Portfolio seeded: profile, 4 projects, 3 experience "
                "items, 2 articles, 2 testimonials."
            )
        )
