"""Presentation only. Authorize aggregates before building the template context."""

from decimal import Decimal, InvalidOperation

from django import template
from django.utils.formats import number_format

register = template.Library()
SYMBOLS = {"PHP": "₱", "USD": "$", "EUR": "€", "GBP": "£", "JPY": "¥"}


def decimal_value(raw):
    try:
        value = Decimal(str(raw))
    except InvalidOperation:
        return None
    return value if value.is_finite() and abs(value.adjusted()) < 128 else None


def display(value, precision=0):
    # Precision is a minimum. Never round away a significant fractional digit.
    places = max(precision, -value.as_tuple().exponent)
    return number_format(value, decimal_pos=places, force_grouping=True)


@register.simple_tag
def metric_value(value, kind="", currency="", precision="", percentage="", state=""):
    if state in ("loading", "error"):
        return {"text": "Loading…" if state == "loading" else "Could not load"}
    if state == "unavailable" or value is None or value == "":
        return {"text": "Unavailable"}
    if kind == "status":
        return {"text": str(value)}
    amount = decimal_value(value)
    if amount is None:
        return {"text": str(value) if not kind else "Unavailable"}
    code = str(currency).upper()
    if kind == "currency" and not (len(code) == 3 and code.isascii() and code.isalpha()):
        return {"text": "Unavailable"}
    digits = 2 if kind == "currency" and code != "JPY" else 0
    if str(precision) in {str(i) for i in range(13)}:
        digits = int(precision)
    text = display(amount, digits)
    result = {"text": text}
    if kind == "currency":
        symbol = SYMBOLS.get(code, code + " ")
        result["text"] = ("−" if amount < 0 else "") + symbol + display(amount.copy_abs(), digits)
        result["currency"] = code
    if kind == "percentage":
        result["text"] += "%"
    rate = decimal_value(percentage)
    if rate is not None:
        result["rate"] = display(rate) + "%"
        result["progress"] = str(min(100, max(0, rate)))
    return result
