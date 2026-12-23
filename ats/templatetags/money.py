import re
from decimal import Decimal
from django import template

register = template.Library()


@register.filter
def rupees(value):
    """Group an amount the Indian way, such as 1,25,000. Other values stay as they are."""
    if not isinstance(value, Decimal):
        return value
    whole, paise = f"{value:.2f}".split(".")
    head = re.sub(r"\B(?=(\d\d)+$)", ",", whole[:-3])
    return ",".join(filter(None, [head, whole[-3:]])) + (
        "" if paise == "00" else "." + paise
    )
