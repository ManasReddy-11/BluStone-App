from django import template
from django.utils import timezone
from django.utils.dateparse import parse_datetime

register = template.Library()


@register.filter
def when(value):
    """Show a stored UTC time as India time, such as 22 Dec 2026, 18:01."""
    try:
        moment = parse_datetime(value) if isinstance(value, str) else value
    except ValueError:
        moment = None
    if not moment:
        return value or ""
    return timezone.localtime(moment).strftime("%d %b %Y, %H:%M")
