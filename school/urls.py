from django.urls import path

from . import views

app_name = "school"

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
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
    path("admissions/status/", views.admission_status, name="admission_status"),
    path("contact/", views.contact, name="contact"),
]
