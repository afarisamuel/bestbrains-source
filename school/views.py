from datetime import datetime, time, timedelta

from django.conf import settings
from django.contrib import messages
from django.core.mail import send_mail
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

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
    SiteSettings,
    StaffMember,
    Testimonial,
    TuitionFee,
)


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


def _send_notification(subject, body, recipient_list):
    send_mail(
        subject=subject,
        message=body,
        from_email=getattr(settings, "DEFAULT_FROM_EMAIL", "noreply@bestbrains.edu"),
        recipient_list=recipient_list,
        fail_silently=True,
    )


def home(request):
    if request.method == "POST" and "newsletter_email" in request.POST:
        if request.POST.get("website", "").strip():
            messages.error(request, "Spam submission detected.")
            return redirect("school:home")
        email = request.POST.get("newsletter_email", "").strip()
        if email:
            _, created = NewsletterSubscriber.objects.get_or_create(email=email)
            if created:
                site = SiteSettings.load()
                _send_notification(
                    f"Subscribed to {site.school_name} Newsletter",
                    f"Thank you for subscribing to updates from {site.school_name}.",
                    [email],
                )
                messages.success(
                    request, "Thank you for subscribing to our school newsletter!"
                )
            else:
                messages.success(
                    request, "You are already subscribed to our school newsletter."
                )
        else:
            messages.error(request, "Please enter a valid email address.")
        return redirect("school:home")

    now = timezone.now()
    today = timezone.localdate()

    context = {
        "home_content": HomePageContent.load(),
        "about_content": AboutPageContent.load(),
        "hero_slides": HeroSlide.objects.filter(is_active=True),
        "stats": SchoolStat.objects.filter(is_active=True)[:4],
        "programs": AcademicProgram.objects.filter(is_active=True)[:6],
        "core_values": CoreValue.objects.filter(is_active=True)[:4],
        "facilities": CampusFacility.objects.filter(is_active=True)[:4],
        "clubs": ClubActivity.objects.filter(is_active=True)[:4],
        "daily_schedule": DailyScheduleItem.objects.filter(is_active=True)[:6],
        "partners": PartnerLogo.objects.filter(is_active=True)[:6],
        "featured_staff": StaffMember.objects.filter(is_active=True)[:4],
        "admission_steps": AdmissionStep.objects.all()[:4],
        "achievements": Achievement.objects.filter(is_active=True)[:3],
        "home_faqs": AdmissionFAQ.objects.filter(is_active=True)[:5],
        "upcoming_events": Event.objects.filter(
            is_published=True, event_date__gte=today
        )[:3],
        "recent_announcements": Announcement.objects.filter(is_published=True)
        .filter(Q(expires_at__isnull=True) | Q(expires_at__gt=now))[:4],
        "featured_gallery": GalleryItem.objects.filter(is_active=True)[:6],
        "testimonials": Testimonial.objects.filter(is_active=True)[:6],
        "active_page": "home",
    }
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

    ics_lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Best Brains School//Events//EN",
        "BEGIN:VEVENT",
        f"UID:event-{event.pk}@bestbrains.edu",
        f"DTSTAMP:{timezone.now().strftime('%Y%m%dT%H%M%SZ')}",
        f"DTSTART:{start_dt.strftime('%Y%m%dT%H%M%S')}",
        f"DTEND:{end_dt.strftime('%Y%m%dT%H%M%S')}",
        f"SUMMARY:{event.title}",
        f"LOCATION:{event.location}",
        f"DESCRIPTION:{event.summary}",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    response = HttpResponse("\r\n".join(ics_lines), content_type="text/calendar")
    response["Content-Disposition"] = f'attachment; filename="{event.slug}.ics"'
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
    }
    return render(request, "school/announcement_detail.html", context)


def admissions(request):
    admission_content = AdmissionPageContent.load()

    if request.method == "POST":
        form = AdmissionApplicationForm(request.POST, request.FILES)
        if form.is_valid():
            application = form.save()
            site = SiteSettings.load()
            _send_notification(
                f"Application Received ({application.reference_code}) - {site.school_name}",
                (
                    f"Dear {application.parent_name},\n\n"
                    f"Thank you for applying to {site.school_name} for "
                    f"{application.student_first_name} {application.student_last_name}.\n"
                    f"Your Reference Code is: {application.reference_code}\n"
                    "You can track your application status anytime on our Admissions Status page."
                ),
                [application.parent_email],
            )
            messages.success(
                request,
                f"Thank you! Application {application.reference_code} for "
                f"{application.student_first_name} {application.student_last_name} "
                "has been submitted successfully.",
            )
            return redirect("school:admissions")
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
    }
    return render(request, "school/admissions.html", context)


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
            "form": form,
            "application": application,
            "searched": searched,
            "active_page": "admissions",
        },
    )


def contact(request):
    contact_content = ContactPageContent.load()

    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            msg = form.save()
            site = SiteSettings.load()
            _send_notification(
                f"We received your message - {site.school_name}",
                f"Hi {msg.name},\n\nThank you for contacting {site.school_name}. Our office will reply shortly.",
                [msg.email],
            )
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


def robots_txt(request):
    sitemap_url = request.build_absolute_uri(reverse("sitemap"))
    lines = [
        "User-agent: *",
        "Allow: /",
        "Disallow: /admin/",
        f"Sitemap: {sitemap_url}",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")
