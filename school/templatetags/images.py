"""Template tag that generates cached thumbnails for uploaded images."""

import hashlib
import logging
from pathlib import Path

from django import template
from django.conf import settings
from PIL import Image, ImageOps

register = template.Library()
logger = logging.getLogger("school.thumbnails")

THUMB_DIR = "thumbs"


def _media_url(filename):
    base = settings.MEDIA_URL.rstrip("/")
    if not base.startswith(("http://", "https://", "/")):
        base = f"/{base}"
    return f"{base}/{THUMB_DIR}/{filename}"


@register.simple_tag
def thumbnail_url(image, width=600):
    """Return a width-limited cached copy of an uploaded image.

    Falls back to the original URL for non-filesystem storage or unsupported
    formats; it never raises inside a template.
    """
    if not image:
        return ""
    try:
        source_path = Path(image.path)
    except (AttributeError, NotImplementedError, ValueError):
        return image.url

    if not source_path.exists():
        return image.url

    try:
        width = int(width)
    except (TypeError, ValueError):
        width = 600

    suffix = source_path.suffix.lower()
    if suffix not in (".jpg", ".jpeg", ".png", ".webp"):
        return image.url

    digest = hashlib.md5(str(source_path).encode("utf-8")).hexdigest()[:10]
    filename = f"{source_path.stem}-{digest}-{width}{suffix}"
    target_dir = Path(settings.MEDIA_ROOT) / THUMB_DIR
    target = target_dir / filename

    try:
        if target.exists() and target.stat().st_mtime >= source_path.stat().st_mtime:
            return _media_url(filename)

        target_dir.mkdir(parents=True, exist_ok=True)
        with Image.open(source_path) as image_file:
            img = ImageOps.exif_transpose(image_file)
            if img.width > width:
                ratio = width / float(img.width)
                img = img.resize(
                    (width, max(1, int(img.height * ratio))),
                    Image.Resampling.LANCZOS,
                )
            if suffix in (".jpg", ".jpeg"):
                img.convert("RGB").save(
                    target, format="JPEG", quality=82, optimize=True
                )
            elif suffix == ".png":
                img.save(target, format="PNG", optimize=True)
            else:
                img.save(target, format="WEBP", quality=82)
    except Exception:
        logger.exception("Could not build thumbnail for %s", source_path)
        return image.url

    return _media_url(filename)
