"""Render the scaffolded Cotton components with real Django context values."""

from decimal import Decimal

from django.template.loader import render_to_string
from django.utils.translation import override


def test_exact_values_and_states():
    from apps.core.templatetags.dashboard_metrics import metric_value

    with override("en"):
        assert metric_value(Decimal("-1250000000.125"), "currency", "PHP")["text"] == (
            "−₱1,250,000,000.125"
        )
        assert metric_value(0, "currency", "PHP")["text"] == "₱0.00"
        assert metric_value("98.5", "percentage")["text"] == "98.5%"
        assert metric_value(None)["text"] == "Unavailable"
        assert metric_value("Ready", "status")["text"] == "Ready"
        assert metric_value(128, percentage=0)["rate"] == "0%"
        assert metric_value(128, percentage=111)["progress"] == "100"
        assert metric_value(128, percentage=111)["rate"] == "111%"
        assert "rate" not in metric_value(128, percentage=None)
        for state in ("unavailable", "loading", "error"):
            assert "12345" not in str(metric_value(12345, state=state))
    with override("de"):
        assert metric_value("1250.25")["text"] == "1.250,25"


def test_legacy_card():
    html = render_to_string(
        "core/widget.html", {"kind": "stat-card", "title": "Records", "value": 0}
    )
    assert "Records" in html and ">0</strong>" in html
    assert "vs May" not in html
