from django.urls import path

from . import views

app_name = "school"

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("programs/<slug:slug>/", views.program_detail, name="program_detail"),
    path("staff/<slug:slug>/", views.staff_detail, name="staff_detail"),
    path("gallery/", views.gallery, name="gallery"),
    path("events/", views.event_list, name="events"),
    path("events/<slug:slug>/", views.event_detail, name="event_detail"),
    path("events/<slug:slug>/calendar.ics", views.event_ics, name="event_ics"),
    path("announcements/", views.announcement_list, name="announcements"),
    path(
        "announcements/<slug:slug>/",
        views.announcement_detail,
        name="announcement_detail",
    ),
    path("admissions/", views.admissions, name="admissions"),
    path(
        "admissions/submitted/",
        views.admission_submitted,
        name="admission_submitted",
    ),
    path("admissions/status/", views.admission_status, name="admission_status"),
    path("admissions/pay/", views.payment_start, name="payment_start"),
    path("admissions/pay/callback/", views.payment_callback, name="payment_callback"),
    path("contact/", views.contact, name="contact"),
    path(
        "newsletter/confirm/<uuid:token>/",
        views.newsletter_confirm,
        name="newsletter_confirm",
    ),
    path(
        "newsletter/unsubscribe/<uuid:token>/",
        views.newsletter_unsubscribe,
        name="newsletter_unsubscribe",
    ),
    path(
        "staff/applications/<int:pk>/documents/<str:field>/",
        views.application_document,
        name="application_document",
    ),
    path("healthz/", views.healthz, name="healthz"),
]
