import json

from django.conf import settings
from django.core.cache import cache
from django.db.models import Q
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone

from .models import Announcement, NavLink, SiteSettings

SCHOOL_JSON_LD_CACHE_KEY = "school_json_ld"

# url_name -> (label, parent url_name). Detail views pass their own
# ``breadcrumbs`` context variable with the real object title instead.
_BREADCRUMB_ROUTES = {
    "school:about": ("About Us", "school:home"),
    "school:gallery": ("Gallery", "school:home"),
    "school:events": ("Events", "school:home"),
    "school:event_detail": ("Events", "school:home"),
    "school:announcements": ("Announcements", "school:home"),
    "school:announcement_detail": ("Announcements", "school:home"),
    "school:admissions": ("Admissions", "school:home"),
    "school:contact": ("Contact Us", "school:home"),
}


def _json_ld(payload):
    """Serialize a schema.org payload safely for inline <script> use."""
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def _absolute(request, path):
    origin = getattr(settings, "SITE_BASE_URL", "").rstrip("/")
    if not origin:
        origin = f"{request.scheme}://{request.get_host()}"
    return f"{origin}{path}" if path.startswith("/") else f"{origin}/{path}"


def _school_json_ld(request, settings_obj):
    cached = cache.get(SCHOOL_JSON_LD_CACHE_KEY)
    if cached is not None:
        return cached

    origin = _absolute(request, "/").rstrip("/")
    if settings_obj.logo:
        logo_url = _absolute(request, settings_obj.logo.url)
    else:
        logo_url = _absolute(request, static("img/logo.png"))
    if settings_obj.og_image:
        image_url = _absolute(request, settings_obj.og_image.url)
    elif settings_obj.default_banner_image:
        image_url = _absolute(request, settings_obj.default_banner_image.url)
    else:
        image_url = _absolute(request, static("img/og-image.jpg"))

    same_as = [
        url
        for url in (
            settings_obj.facebook_url,
            settings_obj.twitter_url,
            settings_obj.instagram_url,
            settings_obj.youtube_url,
            settings_obj.linkedin_url,
        )
        if url
    ]

    school = {
        "@type": "School",
        "@id": f"{origin}/#school",
        "name": settings_obj.school_name,
        "alternateName": settings_obj.short_name,
        "slogan": settings_obj.tagline,
        "description": settings_obj.meta_description or settings_obj.footer_about,
        "url": f"{origin}/",
        "logo": logo_url,
        "image": image_url,
        "email": settings_obj.email,
        "telephone": settings_obj.phone,
        "address": {
            "@type": "PostalAddress",
            "streetAddress": settings_obj.address,
        },
        "contactPoint": {
            "@type": "ContactPoint",
            "telephone": settings_obj.phone,
            "email": settings_obj.email,
            "contactType": "admissions",
        },
    }
    if same_as:
        school["sameAs"] = same_as

    website = {
        "@type": "WebSite",
        "@id": f"{origin}/#website",
        "name": settings_obj.school_name,
        "url": f"{origin}/",
        "publisher": {"@id": f"{origin}/#school"},
        "inLanguage": "en",
    }

    payload = _json_ld({"@context": "https://schema.org", "@graph": [website, school]})
    cache.set(SCHOOL_JSON_LD_CACHE_KEY, payload, 300)
    return payload


def _breadcrumbs(request):
    """Return [{'name': ..., 'url': absolute}] for the current page, or []."""
    match = getattr(request, "resolver_match", None)
    if not match or not match.url_name:
        return []

    key = f"{match.namespace}:{match.url_name}" if match.namespace else match.url_name
    if key == "school:home":
        return []

    route = _BREADCRUMB_ROUTES.get(key)
    if not route:
        return []

    label, parent_name = route
    crumbs = [{"name": "Home", "url": _absolute(request, reverse(parent_name))}]
    if key in {
        "school:event_detail",
        "school:announcement_detail",
        "school:program_detail",
        "school:staff_detail",
    }:
        # Detail title is appended by the view via the ``breadcrumbs``
        # context variable; the processor only supplies the trailhead.
        return crumbs
    crumbs.append({"name": label, "url": _absolute(request, request.path)})
    return crumbs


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

    # Canonical URL: the clean page URL, preserving only ?page=N (page 2+)
    # so paginated pages self-canonicalize instead of pointing at page 1.
    # Filter/search query strings canonicalize to the unfiltered page.
    canonical_url = _absolute(request, request.path)
    page_param = request.GET.get("page", "").strip()
    if page_param.isdigit() and int(page_param) > 1:
        canonical_url = f"{canonical_url}?page={int(page_param)}"

    crumbs = _breadcrumbs(request)

    return {
        "site_settings": settings_obj,
        # Always defined (views override it) with every key present so
        # templates can safely use nested lookups as filter arguments, e.g.
        # ``page_header.meta_description|default:page_header.subtitle|…``.
        "page_header": {
            "eyebrow": "",
            "title": "",
            "subtitle": "",
            "banner_image": None,
            "meta_description": "",
        },
        "site_origin": _absolute(request, "/").rstrip("/"),
        "canonical_url": canonical_url,
        "school_json_ld": _school_json_ld(request, settings_obj),
        "breadcrumbs": crumbs,
        "google_site_verification": getattr(settings, "GOOGLE_SITE_VERIFICATION", ""),
        "bing_site_verification": getattr(settings, "BING_SITE_VERIFICATION", ""),
        "google_analytics_id": getattr(settings, "GOOGLE_ANALYTICS_ID", ""),
        "header_links": header_links,
        "footer_quick_links": footer_quick_links,
        "footer_resource_links": footer_resource_links,
        "ticker_announcements": ticker_announcements,
    }
