from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone

from .models import Announcement, NavLink, SiteSettings


def site_context(request):
    """Injects cached global dynamic site settings, nav links, and ticker notices."""
    settings_obj = cache.get("site_settings_obj")
    if settings_obj is None:
        settings_obj = SiteSettings.load()
        cache.set("site_settings_obj", settings_obj, 300)

    nav_links = cache.get("nav_links_all")
    if nav_links is None:
        nav_links = list(NavLink.objects.filter(is_active=True))
        cache.set("nav_links_all", nav_links, 300)

    header_links = [link for link in nav_links if link.location == "header"]
    footer_quick_links = [
        link for link in nav_links if link.location == "footer_quick"
    ]
    footer_resource_links = [
        link for link in nav_links if link.location == "footer_resources"
    ]

    ticker_announcements = []
    if settings_obj.announcement_ticker_enabled:
        now = timezone.now()
        ticker_announcements = Announcement.objects.filter(
            is_published=True,
        ).filter(
            Q(expires_at__isnull=True) | Q(expires_at__gt=now)
        )[:5]

    return {
        "site_settings": settings_obj,
        "header_links": header_links,
        "footer_quick_links": footer_quick_links,
        "footer_resource_links": footer_resource_links,
        "ticker_announcements": ticker_announcements,
    }
