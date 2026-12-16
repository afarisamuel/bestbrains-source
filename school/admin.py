import csv

from django.conf import settings
from django.contrib import admin, messages
from django.http import HttpResponse
from django.utils.html import format_html

from .services.basic_sms import sync_application_to_basic_sms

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
    ContactMessage,
    ContactPageContent,
    CoreValue,
    DailyScheduleItem,
    Event,
    GalleryCategory,
    GalleryItem,
    GradeMapping,
    HeroSlide,
    HomePageContent,
    NavLink,
    NewsletterSubscriber,
    PageHeader,
    PartnerLogo,
    SchoolStat,
    SiteSettings,
    StaffMember,
    Testimonial,
    TuitionFee,
)


class SingletonAdmin(admin.ModelAdmin):
    """Prevents creating multiple rows or deleting the singleton configuration."""

    def has_add_permission(self, request):
        return not self.model.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


class ImagePreviewMixin:
    """Adds a compact thumbnail preview column for models with an `image` or `photo` field."""

    image_field_name = "image"

    @admin.display(description="Preview")
    def thumbnail_preview(self, obj):
        field = getattr(obj, self.image_field_name, None)
        if field:
            return format_html(
                '<img src="{}" style="height: 40px; width: 60px; object-fit: cover; border-radius: 4px;" />',
                field.url,
            )
        return "—"


@admin.action(description="Export selected rows to CSV")
def export_as_csv(modeladmin, request, queryset):
    meta = modeladmin.model._meta
    field_names = [field.name for field in meta.fields]

    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="{meta.model_name}_export.csv"'
    writer = csv.writer(response)
    writer.writerow(field_names)
    for obj in queryset:
        writer.writerow([getattr(obj, field) for field in field_names])
    return response


@admin.register(SiteSettings)
class SiteSettingsAdmin(SingletonAdmin):
    fieldsets = (
        (
            "School Identity & Branding",
            {
                "fields": (
                    "school_name",
                    "short_name",
                    "tagline",
                    "logo",
                    "favicon",
                    ("primary_color", "accent_color"),
                )
            },
        ),
        (
            "Contact & Location",
            {
                "fields": (
                    "email",
                    ("phone", "secondary_phone"),
                    "address",
                    "office_hours",
                    "map_embed_url",
                )
            },
        ),
        (
            "Social Media Links",
            {
                "fields": (
                    "facebook_url",
                    "twitter_url",
                    "instagram_url",
                    "youtube_url",
                    "linkedin_url",
                )
            },
        ),
        (
            "Footer & Global Banners",
            {
                "fields": (
                    "footer_about",
                    "copyright_text",
                    ("admissions_open", "admissions_badge_text"),
                    "announcement_ticker_enabled",
                )
            },
        ),
        (
            "SEO & Social Sharing",
            {
                "fields": (
                    "meta_description",
                    "og_image",
                    "default_banner_image",
                )
            },
        ),
    )


@admin.register(NavLink)
class NavLinkAdmin(admin.ModelAdmin):
    list_display = ("label", "url", "location", "order", "is_active")
    list_filter = ("location", "is_active")
    list_editable = ("order", "is_active")


@admin.register(PageHeader)
class PageHeaderAdmin(admin.ModelAdmin):
    list_display = ("page_slug", "title", "eyebrow")


@admin.register(HeroSlide)
class HeroSlideAdmin(ImagePreviewMixin, admin.ModelAdmin):
    list_display = ("thumbnail_preview", "title", "order", "is_active")
    list_editable = ("order", "is_active")


@admin.register(HomePageContent)
class HomePageContentAdmin(SingletonAdmin):
    pass


@admin.register(SchoolStat)
class SchoolStatAdmin(admin.ModelAdmin):
    list_display = ("value", "label", "icon_name", "order", "is_active")
    list_editable = ("order", "is_active")


@admin.register(AcademicProgram)
class AcademicProgramAdmin(admin.ModelAdmin):
    list_display = ("title", "grade_range", "order", "is_active")
    list_editable = ("order", "is_active")


@admin.register(Testimonial)
class TestimonialAdmin(admin.ModelAdmin):
    list_display = ("author_name", "author_role", "order", "is_active")
    list_editable = ("order", "is_active")


@admin.register(AboutPageContent)
class AboutPageContentAdmin(SingletonAdmin):
    pass


@admin.register(CoreValue)
class CoreValueAdmin(admin.ModelAdmin):
    list_display = ("title", "icon_name", "order", "is_active")
    list_editable = ("order", "is_active")


@admin.register(StaffMember)
class StaffMemberAdmin(ImagePreviewMixin, admin.ModelAdmin):
    image_field_name = "photo"
    list_display = ("thumbnail_preview", "name", "role", "department", "is_leadership", "order", "is_active")
    list_filter = ("is_leadership", "is_active", "department")
    list_editable = ("order", "is_active")
    search_fields = ("name", "role", "department")


@admin.register(GalleryCategory)
class GalleryCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "order")
    prepopulated_fields = {"slug": ("name",)}
    list_editable = ("order",)


@admin.register(GalleryItem)
class GalleryItemAdmin(ImagePreviewMixin, admin.ModelAdmin):
    list_display = ("thumbnail_preview", "title", "category", "taken_date", "is_featured", "order", "is_active")
    list_filter = ("category", "is_featured", "is_active")
    list_editable = ("is_featured", "order", "is_active")
    search_fields = ("title", "caption")


@admin.register(Event)
class EventAdmin(ImagePreviewMixin, admin.ModelAdmin):
    list_display = ("thumbnail_preview", "title", "category", "event_date", "location", "is_featured", "is_published")
    list_filter = ("category", "is_featured", "is_published", "event_date")
    prepopulated_fields = {"slug": ("title",)}
    search_fields = ("title", "summary", "location")
    date_hierarchy = "event_date"


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "priority", "category", "published_at", "is_pinned", "is_published")
    list_filter = ("priority", "is_pinned", "is_published")
    prepopulated_fields = {"slug": ("title",)}
    search_fields = ("title", "summary", "body")
    date_hierarchy = "published_at"


@admin.register(AdmissionPageContent)
class AdmissionPageContentAdmin(SingletonAdmin):
    pass


@admin.register(AdmissionStep)
class AdmissionStepAdmin(admin.ModelAdmin):
    list_display = ("step_number", "title", "order")
    list_editable = ("order",)


@admin.register(AdmissionRequirement)
class AdmissionRequirementAdmin(admin.ModelAdmin):
    list_display = ("grade_level", "title", "order")
    list_editable = ("order",)


@admin.register(TuitionFee)
class TuitionFeeAdmin(admin.ModelAdmin):
    list_display = ("grade_level", "tuition_amount", "registration_fee", "billing_cycle", "order")
    list_editable = ("order",)


@admin.register(AdmissionFAQ)
class AdmissionFAQAdmin(admin.ModelAdmin):
    list_display = ("question", "order", "is_active")
    list_editable = ("order", "is_active")


def _bulk_enroll_applications(
    modeladmin, request, queryset, confirm_different_child=False
):
    synced = 0
    failed = 0
    for application in queryset:
        if application.status != "accepted":
            application.status = "accepted"
            application.save(update_fields=["status"])
        ok, msg = sync_application_to_basic_sms(
            application, confirm_different_child=confirm_different_child
        )
        if ok:
            synced += 1
        else:
            failed += 1
            modeladmin.message_user(
                request,
                f"{application.reference_code}: {msg}",
                level=messages.WARNING,
            )
    if synced:
        modeladmin.message_user(
            request,
            f"Successfully approved and synced {synced} application(s) to Basic-SMS.",
            level=messages.SUCCESS,
        )
    elif failed == 0:
        modeladmin.message_user(
            request, "No applications selected.", level=messages.INFO
        )


@admin.action(description="Approve & Enroll in Basic-SMS")
def approve_and_sync_to_sms(modeladmin, request, queryset):
    _bulk_enroll_applications(modeladmin, request, queryset, confirm_different_child=False)


@admin.action(description="Force Enroll in Basic-SMS (Confirm Different Child)")
def force_enroll_to_sms(modeladmin, request, queryset):
    _bulk_enroll_applications(modeladmin, request, queryset, confirm_different_child=True)


@admin.register(AdmissionApplication)
class AdmissionApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "reference_code",
        "student_first_name",
        "student_last_name",
        "applying_grade",
        "parent_name",
        "parent_email",
        "status",
        "sms_enrollment_num",
        "sms_synced_at",
        "submitted_at",
    )
    list_filter = ("status", "applying_grade", "submitted_at")
    search_fields = (
        "reference_code",
        "student_first_name",
        "student_last_name",
        "parent_name",
        "parent_email",
        "sms_enrollment_num",
    )
    readonly_fields = (
        "reference_code",
        "submitted_at",
        "sms_student_id",
        "sms_enrollment_num",
        "sms_synced_at",
        "sms_sync_error",
    )
    actions = [approve_and_sync_to_sms, force_enroll_to_sms, export_as_csv]

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if (
            obj.status == "accepted"
            and not obj.sms_student_id
            and getattr(settings, "BASIC_SMS_MASTER_API_KEY", "")
        ):
            ok, msg = sync_application_to_basic_sms(obj)
            self.message_user(
                request,
                f"{obj.reference_code}: {msg}",
                level=messages.SUCCESS if ok else messages.WARNING,
            )


@admin.register(ContactPageContent)
class ContactPageContentAdmin(SingletonAdmin):
    pass


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ("subject", "name", "email", "is_read", "submitted_at")
    list_filter = ("is_read", "submitted_at")
    search_fields = ("name", "email", "subject", "message")
    readonly_fields = ("submitted_at",)
    actions = [export_as_csv]


@admin.register(CampusFacility)
class CampusFacilityAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "order", "is_active")
    list_filter = ("category", "is_active")
    list_editable = ("order", "is_active")


@admin.register(Achievement)
class AchievementAdmin(admin.ModelAdmin):
    list_display = ("title", "year", "issuing_body", "order", "is_active")
    list_filter = ("year", "is_active")
    list_editable = ("order", "is_active")


@admin.register(NewsletterSubscriber)
class NewsletterSubscriberAdmin(admin.ModelAdmin):
    list_display = ("email", "is_active", "subscribed_at")
    list_filter = ("is_active", "subscribed_at")
    search_fields = ("email",)
    readonly_fields = ("subscribed_at",)
    actions = [export_as_csv]


@admin.register(GradeMapping)
class GradeMappingAdmin(admin.ModelAdmin):
    list_display = ("applying_grade", "sms_level", "sms_class_id")
    list_editable = ("sms_level", "sms_class_id")


@admin.register(ClubActivity)
class ClubActivityAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "schedule", "order", "is_active")
    list_filter = ("category", "is_active")
    list_editable = ("order", "is_active")


@admin.register(DailyScheduleItem)
class DailyScheduleItemAdmin(admin.ModelAdmin):
    list_display = ("time_range", "activity", "division", "order", "is_active")
    list_editable = ("order", "is_active")


@admin.register(PartnerLogo)
class PartnerLogoAdmin(ImagePreviewMixin, admin.ModelAdmin):
    image_field_name = "logo"
    list_display = ("thumbnail_preview", "name", "category", "order", "is_active")
    list_editable = ("order", "is_active")
