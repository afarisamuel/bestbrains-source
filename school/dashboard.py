from django.utils import timezone

from .models import (
    AdmissionApplication,
    Announcement,
    ContactMessage,
    Event,
    NewsletterSubscriber,
)


def dashboard_callback(request, context):
    """Populates live school KPI metrics for the Django Unfold admin dashboard."""
    today = timezone.localdate()
    context.update(
        {
            "kpi_cards": [
                {
                    "title": "New applications",
                    "value": AdmissionApplication.objects.filter(
                        status__in=["submitted", "review"]
                    ).count(),
                    "subtitle": "Submitted or under review",
                    "url": "/admin/school/admissionapplication/",
                    "icon": "school",
                },
                {
                    "title": "Pending Basic-SMS Sync",
                    "value": AdmissionApplication.objects.filter(
                        status="accepted", sms_student_id=""
                    ).count(),
                    "subtitle": "Accepted awaiting SMS enrollment",
                    "url": "/admin/school/admissionapplication/?status__exact=accepted",
                    "icon": "sync_alt",
                },
                {
                    "title": "Unread inquiries",
                    "value": ContactMessage.objects.filter(is_read=False).count(),
                    "subtitle": "Contact inquiries needing reply",
                    "url": "/admin/school/contactmessage/?is_read__exact=0",
                    "icon": "mail",
                },
                {
                    "title": "Upcoming Events",
                    "value": Event.objects.filter(
                        is_published=True, event_date__gte=today
                    ).count(),
                    "subtitle": f"{Announcement.objects.filter(is_published=True).count()} active notices",
                    "url": "/admin/school/event/",
                    "icon": "event",
                },
                {
                    "title": "Newsletter Subscribers",
                    "value": NewsletterSubscriber.objects.filter(is_active=True).count(),
                    "subtitle": "Active email subscribers",
                    "url": "/admin/school/newslettersubscriber/",
                    "icon": "mark_email_read",
                },
            ],
            "recent_applications": AdmissionApplication.objects.all()[:5],
        }
    )
    return context
