"""Transactional email built from templates.

Every send is logged and never allowed to break the user-facing request; the
caller receives ``True``/``False`` and failures are recorded for operators.
"""

import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.utils import timezone

logger = logging.getLogger("school.notifications")


def staff_recipients():
    """Return the configured staff inboxes, falling back to the public address."""
    recipients = list(getattr(settings, "NOTIFICATION_EMAILS", []) or [])
    if not recipients:
        from .models import SiteSettings

        recipients = [SiteSettings.load().email]
    return [address for address in recipients if address]


def site_url():
    return getattr(settings, "SITE_BASE_URL", "").rstrip("/")


def _send(subject, template_base, context, to, reply_to=None, attachments=None):
    to = [address for address in to if address]
    if not to:
        logger.warning("Skipped email %r: no recipients", subject)
        return False

    context = {
        "site_url": site_url(),
        "site_name": "Best Brains",
        "year": timezone.now().year,
        **context,
    }
    try:
        text_body = render_to_string(f"emails/{template_base}.txt", context)
        html_body = render_to_string(f"emails/{template_base}.html", context)
        message = EmailMultiAlternatives(
            subject=subject,
            body=text_body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=to,
            reply_to=reply_to or None,
        )
        message.attach_alternative(html_body, "text/html")
        for filename, content, mimetype in attachments or []:
            message.attach(filename, content, mimetype)
        message.send()
    except Exception:
        logger.exception("Failed to send email %r to %s", subject, to)
        return False
    logger.info("Sent email %r to %s", subject, to)
    return True


def send_application_received(application):
    """Acknowledge the family and alert the admissions team."""
    staff = staff_recipients()
    context = {
        "application": application,
        "student_name": (
            f"{application.student_first_name} {application.student_last_name}"
        ),
        "status_url": f"{site_url()}/admissions/status/",
    }
    sent = _send(
        subject=f"Application received: {application.reference_code}",
        template_base="application_received",
        context=context,
        to=[application.parent_email],
        reply_to=staff,
    )
    staff_sent = _send(
        subject=(
            f"New application: {context['student_name']} "
            f"({application.reference_code})"
        ),
        template_base="staff_new_application",
        context=context,
        to=staff,
        reply_to=[application.parent_email],
    )
    return sent and staff_sent


def send_contact_acknowledgement(message):
    """Acknowledge an inquiry and notify the office."""
    staff = staff_recipients()
    context = {"message": message}
    sent = _send(
        subject="We received your message",
        template_base="contact_received",
        context=context,
        to=[message.email],
        reply_to=staff,
    )
    staff_sent = _send(
        subject=f"New inquiry: {message.subject}",
        template_base="staff_new_contact",
        context=context,
        to=staff,
        reply_to=[message.email],
    )
    return sent and staff_sent


def send_application_status_update(application, previous_status):
    """Tell the family when their application moves to a new status."""
    context = {
        "application": application,
        "previous_status": previous_status,
        "status_url": f"{site_url()}/admissions/status/",
    }
    return _send(
        subject=(
            f"Application update: {application.reference_code} is now "
            f"{application.get_status_display()}"
        ),
        template_base="application_status_changed",
        context=context,
        to=[application.parent_email],
        reply_to=staff_recipients(),
    )


def send_newsletter_confirmation(subscriber, confirm_url, unsubscribe_url):
    context = {
        "subscriber": subscriber,
        "confirm_url": confirm_url,
        "unsubscribe_url": unsubscribe_url,
    }
    return _send(
        subject="Confirm your newsletter subscription",
        template_base="newsletter_confirm",
        context=context,
        to=[subscriber.email],
    )
