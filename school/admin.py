import csv

from django.conf import settings
from django.contrib import admin, messages
from django.contrib.auth.admin import GroupAdmin as BaseGroupAdmin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import Group, User
from django.db import models as db_models
from django.http import HttpResponse
from django.urls import reverse
from django.utils.html import format_html
from unfold.admin import ModelAdmin as UnfoldModelAdmin
from unfold.contrib.forms.widgets import WysiwygWidget
from unfold.forms import AdminPasswordChangeForm, UserChangeForm, UserCreationForm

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
    ApplicationPayment,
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
from .services import notifications
from .services.basic_sms import sync_application_to_basic_sms


class SingletonAdmin(UnfoldModelAdmin):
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
class NavLinkAdmin(UnfoldModelAdmin):
    list_display = ("label", "url", "location", "order", "is_active")
    list_filter = ("location", "is_active")
    list_editable = ("order", "is_active")


@admin.register(PageHeader)
class PageHeaderAdmin(UnfoldModelAdmin):
    list_display = ("page_slug", "title", "eyebrow")


@admin.register(HeroSlide)
class HeroSlideAdmin(ImagePreviewMixin, UnfoldModelAdmin):
    list_display = ("thumbnail_preview", "title", "order", "is_active")
    list_editable = ("order", "is_active")


@admin.register(HomePageContent)
class HomePageContentAdmin(SingletonAdmin):
    pass


@admin.register(SchoolStat)
class SchoolStatAdmin(UnfoldModelAdmin):
    list_display = ("value", "label", "icon_name", "order", "is_active")
    list_editable = ("order", "is_active")


@admin.register(AcademicProgram)
class AcademicProgramAdmin(UnfoldModelAdmin):
    list_display = ("title", "grade_range", "slug", "order", "is_active")
    list_editable = ("order", "is_active")
    prepopulated_fields = {"slug": ("title",)}
    search_fields = ("title", "grade_range", "description")


@admin.register(Testimonial)
class TestimonialAdmin(UnfoldModelAdmin):
    list_display = ("author_name", "author_role", "order", "is_active")
    list_editable = ("order", "is_active")


@admin.register(AboutPageContent)
class AboutPageContentAdmin(SingletonAdmin):
    formfield_overrides = {db_models.TextField: {"widget": WysiwygWidget}}


@admin.register(CoreValue)
class CoreValueAdmin(UnfoldModelAdmin):
    list_display = ("title", "icon_name", "order", "is_active")
    list_editable = ("order", "is_active")


@admin.register(StaffMember)
class StaffMemberAdmin(ImagePreviewMixin, UnfoldModelAdmin):
    image_field_name = "photo"
    list_display = ("thumbnail_preview", "name", "role", "department", "is_leadership", "order", "is_active")
    list_filter = ("is_leadership", "is_active", "department")
    list_editable = ("order", "is_active")
    search_fields = ("name", "role", "department")
    prepopulated_fields = {"slug": ("name",)}


@admin.register(GalleryCategory)
class GalleryCategoryAdmin(UnfoldModelAdmin):
    list_display = ("name", "slug", "order")
    prepopulated_fields = {"slug": ("name",)}
    list_editable = ("order",)


@admin.register(GalleryItem)
class GalleryItemAdmin(ImagePreviewMixin, UnfoldModelAdmin):
    list_display = ("thumbnail_preview", "title", "category", "taken_date", "is_featured", "order", "is_active")
    list_filter = ("category", "is_featured", "is_active")
    list_editable = ("is_featured", "order", "is_active")
    search_fields = ("title", "caption")


@admin.register(Event)
class EventAdmin(ImagePreviewMixin, UnfoldModelAdmin):
    formfield_overrides = {db_models.TextField: {"widget": WysiwygWidget}}
    list_display = ("thumbnail_preview", "title", "category", "event_date", "location", "is_featured", "is_published")
    list_filter = ("category", "is_featured", "is_published", "event_date")
    prepopulated_fields = {"slug": ("title",)}
    search_fields = ("title", "summary", "location")
    date_hierarchy = "event_date"


@admin.register(Announcement)
class AnnouncementAdmin(UnfoldModelAdmin):
    formfield_overrides = {db_models.TextField: {"widget": WysiwygWidget}}
    list_display = ("title", "priority", "category", "published_at", "is_pinned", "is_published")
    list_filter = ("priority", "is_pinned", "is_published")
    prepopulated_fields = {"slug": ("title",)}
    search_fields = ("title", "summary", "body")
    date_hierarchy = "published_at"


@admin.register(AdmissionPageContent)
class AdmissionPageContentAdmin(SingletonAdmin):
    formfield_overrides = {db_models.TextField: {"widget": WysiwygWidget}}


@admin.register(AdmissionStep)
class AdmissionStepAdmin(UnfoldModelAdmin):
    list_display = ("step_number", "title", "order")
    list_editable = ("order",)


@admin.register(AdmissionRequirement)
class AdmissionRequirementAdmin(UnfoldModelAdmin):
    list_display = ("grade_level", "title", "order")
    list_editable = ("order",)


@admin.register(TuitionFee)
class TuitionFeeAdmin(UnfoldModelAdmin):
    list_display = ("grade_level", "tuition_amount", "registration_fee", "billing_cycle", "order")
    list_editable = ("order",)


@admin.register(AdmissionFAQ)
class AdmissionFAQAdmin(UnfoldModelAdmin):
    list_display = ("question", "order", "is_active")
    list_editable = ("order", "is_active")


def _bulk_enroll_applications(
    modeladmin, request, queryset, confirm_different_child=False
):
    synced = 0
    failed = 0
    for application in queryset:
        previous_status = application.status
        if previous_status != "accepted":
            application.status = "accepted"
            application.save(update_fields=["status"])
            notifications.send_application_status_update(
                application,
                dict(AdmissionApplication.STATUS_CHOICES).get(
                    previous_status, previous_status
                ),
            )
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
class AdmissionApplicationAdmin(UnfoldModelAdmin):
    list_display = (
        "reference_code",
        "student_first_name",
        "student_last_name",
        "applying_grade",
        "parent_name",
        "parent_email",
        "status",
        "possible_duplicate",
        "sms_enrollment_num",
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
        "possible_duplicate",
        "birth_certificate_link",
        "academic_transcript_link",
        "immunization_record_link",
        "payment_status",
        "sms_student_id",
        "sms_enrollment_num",
        "sms_synced_at",
        "sms_sync_error",
    )
    fieldsets = (
        (
            "Student",
            {
                "fields": (
                    "student_first_name",
                    "student_last_name",
                    "date_of_birth",
                    "gender",
                    "applying_grade",
                    "previous_school",
                )
            },
        ),
        (
            "Parent / Guardian",
            {
                "fields": (
                    "parent_name",
                    "parent_email",
                    "parent_phone",
                    "address",
                    "notes",
                )
            },
        ),
        (
            "Documents (private)",
            {
                "fields": (
                    "birth_certificate_link",
                    "academic_transcript_link",
                    "immunization_record_link",
                ),
                "description": (
                    "Documents are stored outside the public media folder and "
                    "downloads are logged."
                ),
            },
        ),
        (
            "Review",
            {
                "fields": (
                    "reference_code",
                    "status",
                    "submitted_at",
                    "possible_duplicate",
                    "payment_status",
                )
            },
        ),
        (
            "Basic-SMS sync",
            {
                "fields": (
                    "sms_student_id",
                    "sms_enrollment_num",
                    "sms_synced_at",
                    "sms_sync_error",
                ),
                "classes": ("collapse",),
            },
        ),
    )
    actions = [approve_and_sync_to_sms, force_enroll_to_sms, export_as_csv]

    def _document_link(self, obj, field_name, label):
        document = getattr(obj, field_name, None)
        if not document:
            return "—"
        return format_html(
            '<a href="{}" target="_blank" rel="noopener">{} (download)</a>',
            reverse(
                "school:application_document",
                kwargs={"pk": obj.pk, "field": field_name},
            ),
            label,
        )

    @admin.display(description="Birth certificate")
    def birth_certificate_link(self, obj):
        return self._document_link(obj, "birth_certificate", "Birth certificate")

    @admin.display(description="Academic transcript")
    def academic_transcript_link(self, obj):
        return self._document_link(obj, "academic_transcript", "Academic transcript")

    @admin.display(description="Immunization record")
    def immunization_record_link(self, obj):
        return self._document_link(obj, "immunization_record", "Immunization record")

    @admin.display(boolean=True, description="Possible duplicate")
    def possible_duplicate(self, obj):
        return (
            AdmissionApplication.objects.filter(
                student_first_name__iexact=obj.student_first_name,
                student_last_name__iexact=obj.student_last_name,
                date_of_birth=obj.date_of_birth,
            )
            .exclude(pk=obj.pk)
            .exists()
        )

    @admin.display(description="Application fee")
    def payment_status(self, obj):
        payment = ApplicationPayment.objects.filter(application=obj).first()
        if payment is None:
            return "Not started"
        return format_html(
            "{} — {} {}",
            payment.get_status_display(),
            payment.amount,
            payment.currency,
        )

    def save_model(self, request, obj, form, change):
        previous_status = None
        if change:
            previous_status = (
                AdmissionApplication.objects.filter(pk=obj.pk)
                .values_list("status", flat=True)
                .first()
            )
        super().save_model(request, obj, form, change)

        if change and previous_status and previous_status != obj.status:
            notifications.send_application_status_update(
                obj,
                dict(AdmissionApplication.STATUS_CHOICES).get(
                    previous_status, previous_status
                ),
            )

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


@admin.action(description="Mark selected messages as read")
def mark_messages_read(modeladmin, request, queryset):
    updated = queryset.update(is_read=True)
    modeladmin.message_user(
        request, f"Marked {updated} message(s) as read.", level=messages.SUCCESS
    )


@admin.action(description="Mark selected messages as unread")
def mark_messages_unread(modeladmin, request, queryset):
    updated = queryset.update(is_read=False)
    modeladmin.message_user(
        request, f"Marked {updated} message(s) as unread.", level=messages.SUCCESS
    )


@admin.register(ContactMessage)
class ContactMessageAdmin(UnfoldModelAdmin):
    list_display = ("subject", "name", "email", "is_read", "submitted_at")
    list_filter = ("is_read", "submitted_at")
    search_fields = ("name", "email", "subject", "message")
    readonly_fields = ("submitted_at",)
    actions = [mark_messages_read, mark_messages_unread, export_as_csv]


@admin.register(CampusFacility)
class CampusFacilityAdmin(UnfoldModelAdmin):
    list_display = ("title", "category", "order", "is_active")
    list_filter = ("category", "is_active")
    list_editable = ("order", "is_active")


@admin.register(Achievement)
class AchievementAdmin(UnfoldModelAdmin):
    list_display = ("title", "year", "issuing_body", "order", "is_active")
    list_filter = ("year", "is_active")
    list_editable = ("order", "is_active")


@admin.action(description="Resend confirmation email")
def resend_newsletter_confirmation(modeladmin, request, queryset):
    sent = 0
    for subscriber in queryset:
        confirm_url = request.build_absolute_uri(
            reverse(
                "school:newsletter_confirm",
                kwargs={"token": subscriber.confirmation_token},
            )
        )
        unsubscribe_url = request.build_absolute_uri(
            reverse(
                "school:newsletter_unsubscribe",
                kwargs={"token": subscriber.unsubscribe_token},
            )
        )
        if notifications.send_newsletter_confirmation(
            subscriber, confirm_url, unsubscribe_url
        ):
            sent += 1
    modeladmin.message_user(
        request, f"Sent {sent} confirmation email(s).", level=messages.SUCCESS
    )


@admin.register(NewsletterSubscriber)
class NewsletterSubscriberAdmin(UnfoldModelAdmin):
    list_display = (
        "email",
        "is_confirmed",
        "is_active",
        "confirmed_at",
        "unsubscribed_at",
        "subscribed_at",
    )
    list_filter = ("is_confirmed", "is_active", "subscribed_at")
    search_fields = ("email",)
    readonly_fields = ("confirmation_token", "unsubscribe_token", "subscribed_at")
    actions = [resend_newsletter_confirmation, export_as_csv]


@admin.register(ApplicationPayment)
class ApplicationPaymentAdmin(UnfoldModelAdmin):
    list_display = (
        "reference",
        "application",
        "provider",
        "amount",
        "currency",
        "status",
        "paid_at",
        "created_at",
    )
    list_filter = ("provider", "status", "created_at")
    search_fields = (
        "reference",
        "provider_reference",
        "application__reference_code",
        "application__parent_email",
    )
    readonly_fields = (
        "reference",
        "provider",
        "amount",
        "currency",
        "provider_reference",
        "checkout_url",
        "raw_response",
        "created_at",
        "paid_at",
    )

    def has_add_permission(self, request):
        return False


@admin.register(GradeMapping)
class GradeMappingAdmin(UnfoldModelAdmin):
    list_display = ("applying_grade", "sms_level", "sms_class_id")
    list_editable = ("sms_level", "sms_class_id")


@admin.register(ClubActivity)
class ClubActivityAdmin(UnfoldModelAdmin):
    list_display = ("name", "category", "schedule", "order", "is_active")
    list_filter = ("category", "is_active")
    list_editable = ("order", "is_active")


@admin.register(DailyScheduleItem)
class DailyScheduleItemAdmin(UnfoldModelAdmin):
    list_display = ("time_range", "activity", "division", "order", "is_active")
    list_editable = ("order", "is_active")


@admin.register(PartnerLogo)
class PartnerLogoAdmin(ImagePreviewMixin, UnfoldModelAdmin):
    image_field_name = "logo"
    list_display = ("thumbnail_preview", "name", "category", "order", "is_active")
    list_editable = ("order", "is_active")


admin.site.unregister(User)
admin.site.unregister(Group)


@admin.register(User)
class UserAdmin(BaseUserAdmin, UnfoldModelAdmin):
    form = UserChangeForm
    add_form = UserCreationForm
    change_password_form = AdminPasswordChangeForm


@admin.register(Group)
class GroupAdmin(BaseGroupAdmin, UnfoldModelAdmin):
    pass
