import logging
import mimetypes
from datetime import datetime, time, timedelta
from datetime import timezone as dt_timezone
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db import connection
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit

from .forms import AdmissionApplicationForm, ApplicationStatusForm, ContactForm
from .models import (
    AboutPageContent,
    AcademicProgram,
    Achievement,
    AdmissionApplication,
    AdmissionFAQ,
    AdmissionPageContent,
    AdmissionRequirement,
    AdmissionStep,
    Announcement,
    ApplicationPayment,
    CampusFacility,
    ClubActivity,
    ContactPageContent,
    CoreValue,
    DailyScheduleItem,
    Event,
    GalleryCategory,
    GalleryItem,
    HeroSlide,
    HomePageContent,
    NewsletterSubscriber,
    PageHeader,
    PartnerLogo,
    SchoolStat,
    StaffMember,
    Testimonial,
)
from .services import notifications, payments
from .signals import HOME_CACHE_KEY

logger = logging.getLogger("school.views")

ALLOWED_DOCUMENT_FIELDS = {
    "birth_certificate",
    "academic_transcript",
    "immunization_record",
}


def _get_page_header(page_slug, default_title, default_eyebrow="", default_subtitle=""):
    header = PageHeader.objects.filter(page_slug=page_slug).first()
    if header:
        return header
    return {
        "eyebrow": default_eyebrow,
        "title": default_title,
        "subtitle": default_subtitle,
        "banner_image": None,
        "meta_description": default_subtitle,
    }


def _breadcrumbs(request, section_name, section_url_name, current_name):
    """Breadcrumb trail (Home > Section > Current) for detail pages."""
    return [
        {"name": "Home", "url": request.build_absolute_uri(reverse("school:home"))},
        {
            "name": section_name,
            "url": request.build_absolute_uri(reverse(section_url_name)),
        },
        {"name": current_name, "url": request.build_absolute_uri(request.path)},
    ]


def _home_context():
    """Build (or reuse) the cacheable portion of the home page context."""
    cached = cache.get(HOME_CACHE_KEY)
    if cached is not None:
        return cached

    now = timezone.now()
    today = timezone.localdate()

    context = {
        "home_content": HomePageContent.load(),
        "about_content": AboutPageContent.load(),
        "hero_slides": list(HeroSlide.objects.filter(is_active=True)),
        "stats": list(SchoolStat.objects.filter(is_active=True)[:4]),
        "programs": list(AcademicProgram.objects.filter(is_active=True)[:6]),
        "core_values": list(CoreValue.objects.filter(is_active=True)[:4]),
        "facilities": list(CampusFacility.objects.filter(is_active=True)[:4]),
        "clubs": list(ClubActivity.objects.filter(is_active=True)[:4]),
        "daily_schedule": list(
            DailyScheduleItem.objects.filter(is_active=True)[:6]
        ),
        "partners": list(PartnerLogo.objects.filter(is_active=True)[:6]),
        "featured_staff": list(StaffMember.objects.filter(is_active=True)[:4]),
        "admission_steps": list(AdmissionStep.objects.all()[:4]),
        "achievements": list(Achievement.objects.filter(is_active=True)[:3]),
        "home_faqs": list(AdmissionFAQ.objects.filter(is_active=True)[:5]),
        "upcoming_events": list(
            Event.objects.filter(is_published=True, event_date__gte=today)[:3]
        ),
        "recent_announcements": list(
            Announcement.objects.filter(is_published=True)
            .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))[:4]
        ),
        "featured_gallery": list(
            GalleryItem.objects.filter(is_active=True).select_related("category")[:6]
        ),
        "testimonials": list(Testimonial.objects.filter(is_active=True)[:6]),
    }
    cache.set(HOME_CACHE_KEY, context, 300)
    return context


@ratelimit(key="ip", rate="10/h", method="POST", block=True)
def home(request):
    if request.method == "POST" and "newsletter_email" in request.POST:
        if request.POST.get("website", "").strip():
            messages.error(request, "Spam submission detected.")
            return redirect("school:home")
        email = request.POST.get("newsletter_email", "").strip()
        if not email:
            messages.error(request, "Please enter a valid email address.")
            return redirect("school:home")

        subscriber, created = NewsletterSubscriber.objects.get_or_create(email=email)
        if subscriber.is_confirmed and subscriber.is_active:
            messages.success(
                request, "You are already subscribed to our school newsletter."
            )
            return redirect("school:home")

        confirm_url = request.build_absolute_uri(
            reverse(
                "school:newsletter_confirm",
                kwargs={"token": subscriber.confirmation_token},
            )
        )
        unsubscribe_url = request.build_absolute_uri(
            reverse(
                "school:newsletter_unsubscribe",
                kwargs={"token": subscriber.unsubscribe_token},
            )
        )
        notifications.send_newsletter_confirmation(
            subscriber, confirm_url, unsubscribe_url
        )
        messages.success(
            request,
            "Almost there! Check your inbox and click the confirmation link to "
            "start receiving school news.",
        )
        return redirect("school:home")

    context = {"active_page": "home", **_home_context()}
    return render(request, "school/home.html", context)


def about(request):
    about_content = AboutPageContent.load()
    staff = StaffMember.objects.filter(is_active=True)

    context = {
        "page_header": _get_page_header(
            "about",
            "About Our School",
            "Who We Are",
            "Discover our mission, leadership, and commitment to student success.",
        ),
        "about_content": about_content,
        "stats": SchoolStat.objects.filter(is_active=True)[:4],
        "core_values": CoreValue.objects.filter(is_active=True),
        "programs": AcademicProgram.objects.filter(is_active=True),
        "leadership_team": staff.filter(is_leadership=True),
        "faculty_team": staff.filter(is_leadership=False),
        "active_page": "about",
    }
    return render(request, "school/about.html", context)


def gallery(request):
    categories = GalleryCategory.objects.all()
    selected_category = request.GET.get("category", "").strip()

    items = GalleryItem.objects.filter(is_active=True).select_related("category")
    if selected_category:
        items = items.filter(category__slug=selected_category)

    paginator = Paginator(items, 9)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "page_header": _get_page_header(
            "gallery",
            "Campus Gallery",
            "Life at School",
            "Explore moments from classrooms, labs, athletics, and community events.",
        ),
        "categories": categories,
        "selected_category": selected_category,
        "gallery_items": page_obj,
        "page_obj": page_obj,
        "active_page": "gallery",
        "robots_meta": (
            "noindex, follow"
            if selected_category or page_obj.number > 1
            else "index, follow"
        ),
    }
    return render(request, "school/gallery.html", context)


def event_list(request):
    today = timezone.localdate()
    selected_category = request.GET.get("category", "").strip()
    timeframe = request.GET.get("timeframe", "upcoming").strip()

    events = Event.objects.filter(is_published=True)
    if selected_category:
        events = events.filter(category=selected_category)

    if timeframe == "past":
        events = events.filter(event_date__lt=today).order_by("-event_date")
    elif timeframe == "all":
        events = events.order_by("-event_date")
    else:
        timeframe = "upcoming"
        events = events.filter(event_date__gte=today).order_by("event_date", "start_time")

    paginator = Paginator(events, 9)
    page_obj = paginator.get_page(request.GET.get("page"))

    filtered = (
        selected_category
        or page_obj.number > 1
        or timeframe not in ("upcoming",)
        or "timeframe" in request.GET
    )
    context = {
        "page_header": _get_page_header(
            "events",
            "School Events",
            "Campus Calendar",
            "Stay connected with academic showcases, sports fixtures, and family gatherings.",
        ),
        "events": page_obj,
        "page_obj": page_obj,
        "selected_category": selected_category,
        "timeframe": timeframe,
        "category_choices": Event.CATEGORY_CHOICES,
        "active_page": "events",
        "robots_meta": "noindex, follow" if filtered else "index, follow",
    }
    return render(request, "school/events.html", context)


def event_detail(request, slug):
    event = get_object_or_404(Event, slug=slug, is_published=True)
    related_events = (
        Event.objects.filter(is_published=True)
        .exclude(pk=event.pk)
        .order_by("event_date")[:3]
    )
    context = {
        "event": event,
        "related_events": related_events,
        "active_page": "events",
        "breadcrumbs": _breadcrumbs(request, "Events", "school:events", event.title),
        "event_start_iso": timezone.make_aware(
            datetime.combine(event.event_date, event.start_time or time(9, 0))
        ).isoformat(),
        "event_end_iso": timezone.make_aware(
            datetime.combine(event.event_date, event.end_time)
            if event.end_time
            else datetime.combine(event.event_date, event.start_time or time(9, 0))
            + timedelta(hours=1)
        ).isoformat(),
    }
    return render(request, "school/event_detail.html", context)


def event_ics(request, slug):
    """Exports an Event as a standard iCalendar (.ics) file."""
    event = get_object_or_404(Event, slug=slug, is_published=True)
    start_t = event.start_time or time(9, 0)
    start_dt = datetime.combine(event.event_date, start_t)
    end_dt = (
        datetime.combine(event.event_date, event.end_time)
        if event.end_time
        else start_dt + timedelta(hours=1)
    )

    def escape(value):
        return (
            str(value)
            .replace("\\", "\\\\")
            .replace(";", "\\;")
            .replace(",", "\\,")
            .replace("\n", "\\n")
            .replace("\r", "")
        )

    dereference = timezone.now().astimezone(dt_timezone.utc)
    ics_lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Best Brains School//Events//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:event-{event.pk}@{request.get_host()}",
        f"DTSTAMP:{dereference.strftime('%Y%m%dT%H%M%SZ')}",
        f"DTSTART:{timezone.make_aware(start_dt).astimezone(dt_timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        f"DTEND:{timezone.make_aware(end_dt).astimezone(dt_timezone.utc).strftime('%Y%m%dT%H%M%SZ')}",
        f"SUMMARY:{escape(event.title)}",
        f"LOCATION:{escape(event.location)}",
        f"DESCRIPTION:{escape(event.summary)}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    response = HttpResponse("\r\n".join(ics_lines), content_type="text/calendar")
    response["Content-Disposition"] = f'attachment; filename="{event.slug}.ics"'
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def announcement_list(request):
    now = timezone.now()
    priority = request.GET.get("priority", "").strip()
    query = request.GET.get("q", "").strip()

    announcements = Announcement.objects.filter(is_published=True).filter(
        Q(expires_at__isnull=True) | Q(expires_at__gt=now)
    )
    if priority:
        announcements = announcements.filter(priority=priority)
    if query:
        announcements = announcements.filter(
            Q(title__icontains=query)
            | Q(summary__icontains=query)
            | Q(body__icontains=query)
            | Q(category__icontains=query)
        )

    paginator = Paginator(announcements, 8)
    page_obj = paginator.get_page(request.GET.get("page"))

    context = {
        "page_header": _get_page_header(
            "announcements",
            "Announcements & Notices",
            "Notice Board",
            "Official updates, circulars, and important reminders for families and students.",
        ),
        "announcements": page_obj,
        "page_obj": page_obj,
        "selected_priority": priority,
        "search_query": query,
        "priority_choices": Announcement.PRIORITY_CHOICES,
        "active_page": "announcements",
        "robots_meta": (
            "noindex, follow"
            if priority or query or page_obj.number > 1
            else "index, follow"
        ),
    }
    return render(request, "school/announcements.html", context)


def announcement_detail(request, slug):
    announcement = get_object_or_404(Announcement, slug=slug, is_published=True)
    recent_announcements = (
        Announcement.objects.filter(is_published=True)
        .exclude(pk=announcement.pk)[:4]
    )
    context = {
        "announcement": announcement,
        "recent_announcements": recent_announcements,
        "active_page": "announcements",
        "breadcrumbs": _breadcrumbs(
            request, "Announcements", "school:announcements", announcement.title
        ),
    }
    return render(request, "school/announcement_detail.html", context)


@ratelimit(key="ip", rate="5/h", method="POST", block=True)
def admissions(request):
    admission_content = AdmissionPageContent.load()

    if request.method == "POST":
        form = AdmissionApplicationForm(request.POST, request.FILES)
        if form.is_valid():
            application = form.save()
            request.session["application_reference"] = application.reference_code
            notifications.send_application_received(application)
            messages.success(
                request,
                f"Thank you! Application {application.reference_code} for "
                f"{application.student_first_name} {application.student_last_name} "
                "has been submitted successfully.",
            )
            return redirect("school:admission_submitted")
        messages.error(request, "Please correct the highlighted fields below.")
    else:
        form = AdmissionApplicationForm()

    context = {
        "page_header": _get_page_header(
            "admissions",
            "Admissions",
            "Enroll With Us",
            "Learn how to apply, review requirements and tuition, and submit your application online.",
        ),
        "admission_content": admission_content,
        "steps": AdmissionStep.objects.all(),
        "requirements": AdmissionRequirement.objects.all(),
        "faqs": AdmissionFAQ.objects.filter(is_active=True),
        "form": form,
        "active_page": "admissions",
        "payments_enabled": payments.payments_enabled(),
        "application_fee": payments.application_fee(),
        "fee_currency": getattr(settings, "APPLICATION_FEE_CURRENCY", "USD"),
    }
    return render(request, "school/admissions.html", context)


def _current_application(request):
    reference = request.session.get("application_reference")
    if not reference:
        return None
    return AdmissionApplication.objects.filter(reference_code=reference).first()


@never_cache
def admission_submitted(request):
    application = _current_application(request)
    if application is None:
        return redirect("school:admissions")

    payment = ApplicationPayment.objects.filter(application=application).first()
    context = {
        "application": application,
        "payment": payment,
        "payments_enabled": payments.payments_enabled(),
        "application_fee": payments.application_fee(),
        "fee_currency": getattr(settings, "APPLICATION_FEE_CURRENCY", "USD"),
        "active_page": "admissions",
        "robots_meta": "noindex, nofollow",
    }
    return render(request, "school/admission_submitted.html", context)


@never_cache
@require_POST
@ratelimit(key="ip", rate="10/h", method="POST", block=True)
def payment_start(request):
    application = _current_application(request)
    if application is None or not payments.payments_enabled():
        messages.error(request, "Online payment is not available for this application.")
        return redirect("school:admissions")

    callback_url = request.build_absolute_uri(reverse("school:payment_callback"))
    try:
        payment = payments.start_payment(application, callback_url)
    except Exception:
        logger.exception("Could not start payment for %s", application.reference_code)
        messages.error(
            request,
            "We could not start the payment right now. Please try again or "
            "contact the school office.",
        )
        return redirect("school:admission_submitted")

    if payment.status == "paid":
        messages.success(request, "This application fee has already been paid.")
        return redirect("school:admission_submitted")
    if payment.checkout_url:
        return redirect(payment.checkout_url)

    messages.error(request, "The payment provider did not return a checkout page.")
    return redirect("school:admission_submitted")


@never_cache
def payment_callback(request):
    reference = request.GET.get("reference") or request.GET.get("session_id") or ""
    payment = ApplicationPayment.objects.filter(reference=reference).first()
    if payment is None and reference:
        payment = ApplicationPayment.objects.filter(
            provider_reference=reference
        ).first()

    if payment is None:
        messages.error(request, "We could not find that payment.")
        return redirect("school:admission_submitted")

    request.session["application_reference"] = payment.application.reference_code
    if payments.verify_payment(payment):
        messages.success(
            request, "Payment received. Your application fee is fully paid."
        )
    else:
        messages.error(
            request,
            "We could not confirm the payment yet. If you were charged, please "
            "contact the school office with your reference code.",
        )
    return redirect("school:admission_submitted")


@ratelimit(key="ip", rate="20/h", method="POST", block=True)
def admission_status(request):
    """Allows families to check their application status using reference code and email."""
    application = None
    searched = False

    if request.method == "POST":
        form = ApplicationStatusForm(request.POST)
        searched = True
        if form.is_valid():
            ref = form.cleaned_data["reference_code"].strip().upper()
            email = form.cleaned_data["parent_email"].strip()
            application = AdmissionApplication.objects.filter(
                reference_code__iexact=ref, parent_email__iexact=email
            ).first()
            if not application:
                messages.error(
                    request,
                    "No matching application was found for that reference code and email.",
                )
    else:
        form = ApplicationStatusForm()

    return render(
        request,
        "school/admission_status.html",
        {
            "admission_content": AdmissionPageContent.load(),
            "form": form,
            "application": application,
            "searched": searched,
            "active_page": "admissions",
            "robots_meta": "noindex, nofollow",
        },
    )


@ratelimit(key="ip", rate="5/h", method="POST", block=True)
def contact(request):
    contact_content = ContactPageContent.load()

    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            message = form.save()
            notifications.send_contact_acknowledgement(message)
            messages.success(
                request,
                "Your message has been received. Our school office will get back to you shortly.",
            )
            return redirect("school:contact")
        messages.error(request, "Please check your details and try again.")
    else:
        form = ContactForm()

    context = {
        "page_header": _get_page_header(
            "contact",
            "Contact Us",
            "Connect With Us",
            "Questions, campus tour requests, or general inquiries — we are here to help.",
        ),
        "contact_content": contact_content,
        "form": form,
        "active_page": "contact",
    }
    return render(request, "school/contact.html", context)


def program_detail(request, slug):
    program = get_object_or_404(AcademicProgram, slug=slug, is_active=True)
    other_programs = (
        AcademicProgram.objects.filter(is_active=True)
        .exclude(pk=program.pk)
        .order_by("order", "id")[:3]
    )
    return render(
        request,
        "school/program_detail.html",
        {
            "program": program,
            "other_programs": other_programs,
            "active_page": "about",
            "breadcrumbs": _breadcrumbs(
                request, "About Us", "school:about", program.title
            ),
            "page_header": {
                "eyebrow": "Academic Pathway",
                "title": program.title,
                "subtitle": program.grade_range,
                "banner_image": None,
                "meta_description": program.description[:250],
            },
        },
    )


def staff_detail(request, slug):
    member = get_object_or_404(StaffMember, slug=slug, is_active=True)
    colleagues = (
        StaffMember.objects.filter(is_active=True)
        .exclude(pk=member.pk)
        .order_by("-is_leadership", "order", "name")[:4]
    )
    return render(
        request,
        "school/staff_detail.html",
        {
            "member": member,
            "colleagues": colleagues,
            "active_page": "about",
            "breadcrumbs": _breadcrumbs(
                request, "About Us", "school:about", member.name
            ),
            "page_header": {
                "eyebrow": member.department or "Our Educators",
                "title": member.name,
                "subtitle": member.role,
                "banner_image": None,
                "meta_description": (member.bio or member.role)[:250],
            },
        },
    )


def newsletter_confirm(request, token):
    subscriber = get_object_or_404(NewsletterSubscriber, confirmation_token=token)
    subscriber.confirm()
    return render(
        request,
        "school/newsletter_result.html",
        {
            "title": "Subscription confirmed",
            "message": (
                "Thank you for confirming. You will now receive news and updates "
                "from our school."
            ),
            "active_page": "home",
            "robots_meta": "noindex, nofollow",
        },
    )


def newsletter_unsubscribe(request, token):
    subscriber = get_object_or_404(NewsletterSubscriber, unsubscribe_token=token)
    if request.method == "POST":
        subscriber.unsubscribe()
        return render(
            request,
            "school/newsletter_result.html",
            {
                "title": "You have been unsubscribed",
                "message": (
                    "You will no longer receive our newsletter. You can resubscribe "
                    "at any time from the home page."
                ),
                "active_page": "home",
                "robots_meta": "noindex, nofollow",
            },
        )
    return render(
        request,
        "school/newsletter_result.html",
        {
            "title": "Unsubscribe from our newsletter",
            "message": "Press the button below to stop receiving our newsletter.",
            "show_unsubscribe_form": True,
            "unsubscribe_token": token,
            "active_page": "home",
            "robots_meta": "noindex, nofollow",
        },
    )


@staff_member_required
def application_document(request, pk, field):
    """Stream a private admission document to authenticated staff only."""
    if field not in ALLOWED_DOCUMENT_FIELDS:
        raise Http404("Unknown document.")
    application = get_object_or_404(AdmissionApplication, pk=pk)
    document = getattr(application, field)
    if not document:
        raise Http404("Document not uploaded.")

    try:
        document.open("rb")
    except FileNotFoundError as exc:
        raise Http404("Document file is missing.") from exc

    filename = Path(document.name).name
    content_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"
    logger.info(
        "Private document accessed: %s %s by %s",
        application.reference_code,
        field,
        request.user.get_username(),
    )
    return FileResponse(
        document,
        as_attachment=True,
        filename=filename,
        content_type=content_type,
    )


def healthz(request):
    """Lightweight health check for load balancers and container runtimes."""
    try:
        connection.ensure_connection()
    except Exception:
        logger.exception("Health check failed: database unavailable")
        response = JsonResponse({"status": "error"}, status=503)
    else:
        response = JsonResponse({"status": "ok"})
    response["X-Robots-Tag"] = "noindex, nofollow"
    return response


def ratelimited(request, exception):
    return render(request, "429.html", status=429)


def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse("sitemap"))
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        "Disallow: /admissions/submitted/",
        "Disallow: /admissions/status/",
        "Disallow: /admissions/pay/",
        "Disallow: /newsletter/",
        "Disallow: /staff/applications/",
        "Disallow: /healthz/",
        # Internal search-result pages (also noindex) — don't waste crawl budget.
        "Disallow: /*?q=*",
        f"Sitemap: {sitemap_url}",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")
