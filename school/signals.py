"""Keep cached fragments in sync with admin edits."""

from django.core.cache import cache
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import (
    AboutPageContent,
    AcademicProgram,
    Achievement,
    AdmissionFAQ,
    AdmissionRequirement,
    AdmissionStep,
    Announcement,
    CampusFacility,
    ClubActivity,
    CoreValue,
    DailyScheduleItem,
    Event,
    GalleryItem,
    HeroSlide,
    HomePageContent,
    NavLink,
    PageHeader,
    PartnerLogo,
    SchoolStat,
    SiteSettings,
    StaffMember,
    Testimonial,
)

HOME_CACHE_KEY = "home_page_context"

_CACHED_MODELS = (
    AboutPageContent,
    AcademicProgram,
    Achievement,
    AdmissionFAQ,
    AdmissionRequirement,
    AdmissionStep,
    Announcement,
    CampusFacility,
    ClubActivity,
    CoreValue,
    DailyScheduleItem,
    Event,
    GalleryItem,
    HeroSlide,
    HomePageContent,
    PageHeader,
    PartnerLogo,
    SchoolStat,
    StaffMember,
    Testimonial,
)


def _invalidate_home(*args, **kwargs):
    cache.delete(HOME_CACHE_KEY)


for _model in _CACHED_MODELS:
    post_save.connect(
        _invalidate_home, sender=_model, dispatch_uid=f"home-cache-save-{_model.__name__}"
    )
    post_delete.connect(
        _invalidate_home,
        sender=_model,
        dispatch_uid=f"home-cache-delete-{_model.__name__}",
    )


@receiver(post_save, sender=SiteSettings, dispatch_uid="site-settings-cache")
def _invalidate_site_settings(*args, **kwargs):
    cache.delete("site_settings_obj")
    cache.delete("school_json_ld")


@receiver(post_save, sender=NavLink, dispatch_uid="nav-links-cache-save")
@receiver(post_delete, sender=NavLink, dispatch_uid="nav-links-cache-delete")
def _invalidate_nav_links(*args, **kwargs):
    cache.delete("nav_links_all")
