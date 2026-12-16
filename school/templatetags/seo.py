import json

from django import template
from django.utils.safestring import mark_safe

register = template.Library()


@register.simple_tag
def breadcrumb_json_ld(breadcrumbs):
    """Render a schema.org BreadcrumbList JSON-LD payload for ``breadcrumbs``.

    ``breadcrumbs`` is a list of ``{"name": ..., "url": ...}`` dicts, as
    supplied by the site context processor and detail-page views.
    """
    if not breadcrumbs:
        return ""
    payload = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": index + 1,
                "name": crumb["name"],
                "item": crumb["url"],
            }
            for index, crumb in enumerate(breadcrumbs)
        ],
    }
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    text = text.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return mark_safe(text)
