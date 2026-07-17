from decimal import Decimal, InvalidOperation
from django import template

register = template.Library()


@register.filter
def currency(value):
    """
    Format any numeric-ish value (Decimal, float, int, numeric string, or
    None) as a comma-separated integer, e.g. 946213.97 -> "946,214".
    Falls back to "0" if the value can't be parsed, instead of silently
    returning the raw unformatted string (which is what floatformat does).
    """
    if value is None or value == "":
        return "0"

    if isinstance(value, str):
        value = value.replace(",", "").strip()

    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return "0"

    rounded = int(number.quantize(Decimal("1")))
    return f"{rounded:,}"