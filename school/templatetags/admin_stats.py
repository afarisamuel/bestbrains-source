"""Template tags for the admin dashboard and image helpers."""

from django import template
from django.utils import timezone

from ..models import (
    AdmissionApplication,
    ContactMessage,
    Event,
    NewsletterSubscriber,
)

register = template.Library()


@register.simple_tag
def admin_stats():
    today = timezone.localdate()
    applications = AdmissionApplication.objects.all()
    return {
        "applications_total": applications.count(),
        "applications_new": applications.filter(status="submitted").count(),
        "applications_review": applications.filter(
            status__in=["review", "interview"]
        ).count(),
        "applications_accepted": applications.filter(status="accepted").count(),
        "messages_unread": ContactMessage.objects.filter(is_read=False).count(),
        "subscribers_confirmed": NewsletterSubscriber.objects.filter(
            is_confirmed=True, is_active=True
        ).count(),
        "events_upcoming": Event.objects.filter(
            is_published=True, event_date__gte=today
        ).count(),
    }
