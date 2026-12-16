from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import AcademicProgram, Announcement, Event, StaffMember

# Relative priority for the main static pages. The home page is the most
# important entry point; admissions is the primary conversion page.
_STATIC_PRIORITIES = {
    "school:home": 1.0,
    "school:admissions": 0.9,
    "school:about": 0.8,
    "school:events": 0.8,
    "school:announcements": 0.8,
    "school:gallery": 0.7,
    "school:contact": 0.7,
}


class StaticViewSitemap(Sitemap):
    changefreq = "weekly"

    def items(self):
        # admission_status is a private utility page (noindex) and is
        # deliberately excluded from the sitemap.
        return list(_STATIC_PRIORITIES)

    def location(self, item):
        return reverse(item)

    def priority(self, item):
        return _STATIC_PRIORITIES[item]


class EventSitemap(Sitemap):
    changefreq = "weekly"
    priority = 0.7

    def items(self):
        return Event.objects.filter(is_published=True)

    def lastmod(self, obj):
        return obj.created_at


class AnnouncementSitemap(Sitemap):
    changefreq = "daily"
    priority = 0.7

    def items(self):
        return Announcement.objects.filter(is_published=True)

    def lastmod(self, obj):
        return obj.published_at


class ProgramSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.8

    def items(self):
        return AcademicProgram.objects.filter(is_active=True)

    def location(self, obj):
        return obj.get_absolute_url()


class StaffSitemap(Sitemap):
    changefreq = "monthly"
    priority = 0.6

    def items(self):
        return StaffMember.objects.filter(is_active=True)

    def location(self, obj):
        return obj.get_absolute_url()
