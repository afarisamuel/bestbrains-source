from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from .models import Announcement, Event


class StaticViewSitemap(Sitemap):
    priority = 0.8
    changefreq = "weekly"

    def items(self):
        return [
            "school:home",
            "school:about",
            "school:gallery",
            "school:events",
            "school:announcements",
            "school:admissions",
            "school:admission_status",
            "school:contact",
        ]

    def location(self, item):
        return reverse(item)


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
