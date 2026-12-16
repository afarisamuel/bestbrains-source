import uuid
from io import BytesIO
from pathlib import Path

from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.validators import FileExtensionValidator
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify
from PIL import Image, ImageOps

from .colors import contrast_ratio
from .storage import private_media_storage


def optimize_image_field(image_field, max_width=1600):
    """Resizes oversized uploaded images in-place while preserving aspect ratio."""
    if not image_field or not getattr(image_field, "file", None):
        return
    try:
        image_field.file.seek(0)
        img = Image.open(image_field.file)
        img = ImageOps.exif_transpose(img)
        if img.width <= max_width:
            return
        ratio = max_width / float(img.width)
        new_height = int(float(img.height) * ratio)
        img = img.resize((max_width, new_height), Image.Resampling.LANCZOS)
        buf = BytesIO()
        # Keep the re-encoded bytes consistent with the filename extension so
        # browsers receive the right Content-Type.
        extension = Path(image_field.name).suffix.lower()
        if extension in (".jpg", ".jpeg"):
            img = img.convert("RGB")
            fmt = "JPEG"
        elif extension == ".png":
            fmt = "PNG"
        elif extension == ".webp":
            fmt = "WEBP"
        else:
            fmt = "PNG" if img.mode in ("RGBA", "LA", "P") else "JPEG"
        if fmt == "JPEG" and img.mode != "RGB":
            img = img.convert("RGB")
        img.save(buf, format=fmt, optimize=True, quality=85)
        image_field.save(image_field.name, ContentFile(buf.getvalue()), save=False)
    except Exception:
        # Never block model save if an image format is unsupported
        pass


def _unique_slug(model, value, max_length=180):
    """Build a slug that does not collide with an existing row."""
    base = slugify(value)[:max_length].strip("-") or "item"
    slug = base
    counter = 1
    while model.objects.filter(slug=slug).exists():
        slug = f"{base}-{counter}"
        counter += 1
    return slug


class SingletonModel(models.Model):
    """Abstract base model ensuring only a single row exists in the database."""

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def load(cls):
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class SiteSettings(SingletonModel):
    """Global dynamic configuration, branding, and contact details for the school."""

    school_name = models.CharField(
        max_length=160, default="Best Brains Future Island Preparatory School"
    )
    short_name = models.CharField(max_length=40, default="Best Brains")
    tagline = models.CharField(
        max_length=220,
        default="Nurturing Curious Minds, Building Confident Futures",
    )
    logo = models.ImageField(upload_to="branding/", blank=True, null=True)
    favicon = models.ImageField(upload_to="branding/", blank=True, null=True)

    primary_color = models.CharField(
        max_length=20,
        default="#1B365D",
        help_text="Hex color for primary brand elements (e.g. #1B365D).",
    )
    accent_color = models.CharField(
        max_length=20,
        default="#D97706",
        help_text="Hex color for accent highlights and buttons (e.g. #D97706).",
    )

    email = models.EmailField(default="admissions@bestbrains.edu")
    phone = models.CharField(max_length=40, default="+1 (555) 234-5678")
    secondary_phone = models.CharField(max_length=40, blank=True, default="+1 (555) 234-5679")
    address = models.TextField(default="120 Knowledge Way, Oakridge, CA 94107")
    office_hours = models.CharField(
        max_length=120, default="Mon - Fri: 7:30 AM - 4:30 PM"
    )
    map_embed_url = models.URLField(
        blank=True,
        help_text="Optional Google Maps / OpenStreetMap embed URL for the Contact page.",
    )

    facebook_url = models.URLField(blank=True)
    twitter_url = models.URLField(blank=True)
    instagram_url = models.URLField(blank=True)
    youtube_url = models.URLField(blank=True)
    linkedin_url = models.URLField(blank=True)

    footer_about = models.TextField(
        default=(
            "A forward-thinking K-12 institution dedicated to academic excellence, "
            "character development, and creative discovery."
        )
    )
    copyright_text = models.CharField(
        max_length=180,
        default="Best Brains Future Island Preparatory School. All rights reserved.",
    )

    admissions_open = models.BooleanField(default=True)
    admissions_badge_text = models.CharField(
        max_length=80, default="Admissions Open 2026-2027"
    )
    announcement_ticker_enabled = models.BooleanField(default=True)

    meta_description = models.CharField(
        max_length=260,
        blank=True,
        default="A forward-thinking K-12 school nurturing curious minds and confident futures.",
    )
    og_image = models.ImageField(upload_to="branding/", blank=True, null=True)
    default_banner_image = models.ImageField(
        upload_to="banners/",
        blank=True,
        null=True,
        help_text="Fallback hero background image for pages without a custom PageHeader banner.",
    )

    class Meta:
        verbose_name = "Site Settings"
        verbose_name_plural = "Site Settings"

    def clean(self):
        """Reject brand colours that make white text unreadable on buttons."""
        super().clean()
        for field_name in ("primary_color", "accent_color"):
            value = getattr(self, field_name, "")
            if not value:
                continue
            try:
                ratio = contrast_ratio(value)
            except ValueError as exc:
                raise ValidationError(
                    {field_name: "Enter a valid hex colour such as #1B365D."}
                ) from exc
            if ratio < 3.0:
                raise ValidationError(
                    {
                        field_name: (
                            f"{value} only reaches a {ratio:.1f}:1 contrast ratio "
                            "against white. Choose a darker colour (aim for 4.5:1 "
                            "or higher) so button and heading text stays readable."
                        )
                    }
                )

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        cache.delete("site_settings_obj")

    def __str__(self):
        return self.school_name


class NavLink(models.Model):
    """Dynamic navigation links for header and footer."""

    LOCATION_CHOICES = [
        ("header", "Header Navigation"),
        ("footer_quick", "Footer - Quick Links"),
        ("footer_resources", "Footer - Resources"),
    ]

    label = models.CharField(max_length=60)
    url = models.CharField(
        max_length=200,
        help_text="Relative path (e.g. /about/) or full URL.",
    )
    location = models.CharField(
        max_length=24, choices=LOCATION_CHOICES, default="header"
    )
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["location", "order", "id"]

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        cache.delete("nav_links_all")

    def delete(self, *args, **kwargs):
        super().delete(*args, **kwargs)
        cache.delete("nav_links_all")

    def __str__(self):
        return f"{self.label} ({self.get_location_display()})"


class PageHeader(models.Model):
    """Dynamic page banner/header for each main section."""

    PAGE_CHOICES = [
        ("about", "About Us"),
        ("gallery", "Gallery"),
        ("contact", "Contact Us"),
        ("events", "Events"),
        ("announcements", "Announcements"),
        ("admissions", "Admissions"),
    ]

    page_slug = models.CharField(max_length=30, choices=PAGE_CHOICES, unique=True)
    eyebrow = models.CharField(max_length=80, blank=True)
    title = models.CharField(max_length=160)
    subtitle = models.TextField(blank=True)
    banner_image = models.ImageField(upload_to="banners/", blank=True, null=True)
    meta_description = models.CharField(max_length=260, blank=True)

    class Meta:
        ordering = ["page_slug"]

    def save(self, *args, **kwargs):
        optimize_image_field(self.banner_image)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.get_page_slug_display()} Header"


class HeroSlide(models.Model):
    """Dynamic hero slides displayed on the Home page."""

    eyebrow = models.CharField(max_length=80, blank=True)
    title = models.CharField(max_length=180)
    subtitle = models.TextField()
    cta_primary_text = models.CharField(max_length=60, default="Apply for Admission")
    cta_primary_url = models.CharField(max_length=200, default="/admissions/")
    cta_secondary_text = models.CharField(
        max_length=60, blank=True, default="Explore Programs"
    )
    cta_secondary_url = models.CharField(
        max_length=200, blank=True, default="/about/"
    )
    image = models.ImageField(upload_to="hero/", blank=True, null=True)
    background_image = models.ImageField(
        upload_to="hero/backgrounds/",
        blank=True,
        null=True,
        help_text="Optional full-bleed hero background image.",
    )
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]

    def save(self, *args, **kwargs):
        optimize_image_field(self.image)
        optimize_image_field(self.background_image)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class HomePageContent(SingletonModel):
    """Dynamic section headings and copy for the Home page."""

    stats_eyebrow = models.CharField(max_length=80, default="By The Numbers")
    stats_title = models.CharField(
        max_length=160, default="A Tradition of Measurable Excellence"
    )

    about_eyebrow = models.CharField(max_length=80, default="Welcome to Our School")
    about_title = models.CharField(
        max_length=180, default="Where Potential Meets Purpose"
    )
    about_description = models.TextField(
        default=(
            "At Best Brains Future Island Preparatory School, we combine rigorous academics with hands-on "
            "discovery, arts, athletics, and compassionate mentorship so every student "
            "thrives."
        )
    )
    about_image = models.ImageField(upload_to="home/", blank=True, null=True)
    about_cta_text = models.CharField(max_length=60, default="Discover Our Story")

    programs_eyebrow = models.CharField(max_length=80, default="Academic Pathways")
    programs_title = models.CharField(
        max_length=160, default="Designed for Every Stage of Growth"
    )
    programs_subtitle = models.TextField(
        default="From early foundational learning to university-preparatory honors."
    )

    events_eyebrow = models.CharField(max_length=80, default="Campus Calendar")
    events_title = models.CharField(max_length=160, default="Upcoming Events")

    announcements_eyebrow = models.CharField(max_length=80, default="Notice Board")
    announcements_title = models.CharField(
        max_length=160, default="Latest Announcements"
    )

    gallery_eyebrow = models.CharField(max_length=80, default="Campus Life")
    gallery_title = models.CharField(
        max_length=160, default="Moments Around Campus"
    )

    testimonials_eyebrow = models.CharField(max_length=80, default="Community Voices")
    testimonials_title = models.CharField(
        max_length=160, default="What Parents & Students Say"
    )

    cta_banner_title = models.CharField(
        max_length=180, default="Ready to Join Our Learning Community?"
    )
    cta_banner_subtitle = models.TextField(
        default=(
            "Schedule a campus tour or submit an online application for the upcoming "
            "academic year."
        )
    )
    cta_banner_button_text = models.CharField(
        max_length=60, default="Start Application"
    )
    cta_banner_button_url = models.CharField(max_length=200, default="/admissions/")

    values_eyebrow = models.CharField(max_length=80, default="Why Choose Us")
    values_title = models.CharField(
        max_length=160, default="Values That Shape Every Classroom"
    )
    values_subtitle = models.TextField(
        default="We pair high academic expectations with warmth, integrity, and mentorship."
    )

    facilities_eyebrow = models.CharField(max_length=80, default="Campus Spaces")
    facilities_title = models.CharField(
        max_length=160, default="Modern Facilities Built for Discovery"
    )
    facilities_subtitle = models.TextField(
        default="Purpose-built labs, libraries, studios, and athletic grounds."
    )

    staff_eyebrow = models.CharField(max_length=80, default="Our Educators")
    staff_title = models.CharField(
        max_length=160, default="Meet Our Leadership & Faculty"
    )
    staff_subtitle = models.TextField(
        default="Passionate mentors guiding students every step of the way."
    )

    admissions_eyebrow = models.CharField(max_length=80, default="Tuition & Steps")
    admissions_title = models.CharField(
        max_length=160, default="Transparent Admissions & Fee Overview"
    )
    admissions_subtitle = models.TextField(
        default="Clear pathways and annual tuition plans for every grade division."
    )

    achievements_eyebrow = models.CharField(max_length=80, default="Recognition")
    achievements_title = models.CharField(
        max_length=160, default="Awards & Accreditations"
    )
    achievements_subtitle = models.TextField(
        default="Celebrating student milestones and institutional excellence."
    )

    faq_eyebrow = models.CharField(max_length=80, default="Questions, Answered")
    faq_title = models.CharField(
        max_length=160, default="Frequently Asked Questions"
    )
    faq_subtitle = models.TextField(
        default="Quick answers for prospective families and students."
    )

    newsletter_eyebrow = models.CharField(max_length=80, default="Stay Connected")
    newsletter_title = models.CharField(
        max_length=160, default="Get School News in Your Inbox"
    )
    newsletter_subtitle = models.TextField(
        default="Subscribe for term dates, event invitations, and campus highlights."
    )

    clubs_eyebrow = models.CharField(max_length=80, default="Beyond the Classroom")
    clubs_title = models.CharField(
        max_length=160, default="Clubs, Societies & Athletics"
    )
    clubs_subtitle = models.TextField(
        default="Students build leadership, teamwork, and creativity across 35+ activities."
    )

    schedule_eyebrow = models.CharField(max_length=80, default="A Day at School")
    schedule_title = models.CharField(
        max_length=160, default="Balanced Daily Learning Rhythm"
    )
    schedule_subtitle = models.TextField(
        default="Structured blocks for core academics, hands-on labs, lunch, and enrichment."
    )

    partners_eyebrow = models.CharField(max_length=80, default="Affiliations")
    partners_title = models.CharField(
        max_length=160, default="Accredited & Community Partners"
    )
    partners_subtitle = models.TextField(
        default="Working alongside educational bodies and community organizations."
    )

    visit_eyebrow = models.CharField(max_length=80, default="Visit Campus")
    visit_title = models.CharField(
        max_length=160, default="Schedule a Personal Campus Tour"
    )
    visit_subtitle = models.TextField(
        default="Meet our educators, explore classrooms, and experience our learning community firsthand."
    )
    principal_eyebrow = models.CharField(
        max_length=80, default="Leadership Message"
    )

    class Meta:
        verbose_name = "Home Page Content"
        verbose_name_plural = "Home Page Content"

    def __str__(self):
        return "Home Page Content"


class SchoolStat(models.Model):
    """Dynamic key statistics displayed on the Home and About pages."""

    value = models.CharField(max_length=30)
    label = models.CharField(max_length=80)
    icon_name = models.CharField(
        max_length=40,
        default="award",
        help_text="Icon identifier (e.g. users, award, book, globe).",
    )
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.value} - {self.label}"


class AcademicProgram(models.Model):
    """Dynamic academic divisions/programs showcased on Home and About."""

    title = models.CharField(max_length=120)
    slug = models.SlugField(unique=True, blank=True, max_length=160)
    grade_range = models.CharField(max_length=60)
    description = models.TextField()
    highlights = models.TextField(
        blank=True,
        help_text="Enter one highlight per line.",
    )
    icon_name = models.CharField(max_length=40, default="book")
    image = models.ImageField(upload_to="programs/", blank=True, null=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = _unique_slug(AcademicProgram, self.title)
        optimize_image_field(self.image)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("school:program_detail", kwargs={"slug": self.slug})

    def __str__(self):
        return f"{self.title} ({self.grade_range})"

    def highlight_list(self):
        return [line.strip() for line in self.highlights.splitlines() if line.strip()]


class Testimonial(models.Model):
    """Dynamic parent, student, or alumni testimonials."""

    quote = models.TextField()
    author_name = models.CharField(max_length=100)
    author_role = models.CharField(max_length=100)
    avatar = models.ImageField(upload_to="testimonials/", blank=True, null=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.author_name} ({self.author_role})"


class AboutPageContent(SingletonModel):
    """Dynamic content for the About page."""

    story_eyebrow = models.CharField(max_length=80, default="Our Heritage")
    story_title = models.CharField(
        max_length=180, default="Shaping Tomorrow's Leaders Since 2004"
    )
    story_body = models.TextField(
        default=(
            "Founded in 2004, Best Brains Future Island Preparatory School began with a simple conviction: "
            "every child deserves an inspiring environment that balances intellectual "
            "rigor with creativity and empathy."
        )
    )
    story_image = models.ImageField(upload_to="about/", blank=True, null=True)
    founded_year = models.PositiveIntegerField(default=2004)

    mission_title = models.CharField(max_length=100, default="Our Mission")
    mission_text = models.TextField(
        default=(
            "To empower students with critical thinking, ethical character, and a "
            "lifelong love of learning."
        )
    )

    vision_title = models.CharField(max_length=100, default="Our Vision")
    vision_text = models.TextField(
        default=(
            "To be a leading learning community where students grow into compassionate, "
            "capable global citizens."
        )
    )

    principal_name = models.CharField(max_length=120, default="Dr. Elena Vance")
    principal_title = models.CharField(
        max_length=120, default="Principal & Head of School"
    )
    principal_photo = models.ImageField(upload_to="about/", blank=True, null=True)
    principal_message = models.TextField(
        default=(
            "Education is a partnership between families, educators, and students. "
            "Every day on our campus, we strive to spark curiosity and nurture "
            "confidence in each learner."
        )
    )

    values_eyebrow = models.CharField(max_length=80, default="What Guides Us")
    values_title = models.CharField(max_length=160, default="Our Core Values")

    staff_eyebrow = models.CharField(max_length=80, default="Leadership & Faculty")
    staff_title = models.CharField(
        max_length=160, default="Meet Our Dedicated Educators"
    )
    staff_subtitle = models.TextField(
        default="Experienced mentors committed to every student's success."
    )

    class Meta:
        verbose_name = "About Page Content"
        verbose_name_plural = "About Page Content"

    def __str__(self):
        return "About Page Content"


class CoreValue(models.Model):
    """Dynamic core values displayed on the About page."""

    title = models.CharField(max_length=100)
    description = models.TextField()
    icon_name = models.CharField(max_length=40, default="compass")
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return self.title


class StaffMember(models.Model):
    """Dynamic faculty and leadership directory."""

    name = models.CharField(max_length=120)
    slug = models.SlugField(unique=True, blank=True, max_length=160)
    role = models.CharField(max_length=120)
    department = models.CharField(max_length=100, blank=True)
    bio = models.TextField(blank=True)
    photo = models.ImageField(upload_to="staff/", blank=True, null=True)
    email = models.EmailField(blank=True)
    is_leadership = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-is_leadership", "order", "name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = _unique_slug(StaffMember, self.name)
        optimize_image_field(self.photo)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("school:staff_detail", kwargs={"slug": self.slug})

    def __str__(self):
        return f"{self.name} - {self.role}"


class GalleryCategory(models.Model):
    """Dynamic categories for filtering gallery items."""

    name = models.CharField(max_length=80)
    slug = models.SlugField(unique=True, blank=True)
    description = models.TextField(blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name_plural = "Gallery Categories"
        ordering = ["order", "name"]

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class GalleryItem(models.Model):
    """Dynamic photos and captions for the Gallery page and Home preview."""

    title = models.CharField(max_length=140)
    category = models.ForeignKey(
        GalleryCategory,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="items",
    )
    caption = models.TextField(blank=True)
    image = models.ImageField(upload_to="gallery/", blank=True, null=True)
    taken_date = models.DateField(blank=True, null=True)
    is_featured = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-is_featured", "order", "-id"]

    def save(self, *args, **kwargs):
        optimize_image_field(self.image)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class Event(models.Model):
    """Dynamic school events for Events list, detail, and Home preview."""

    CATEGORY_CHOICES = [
        ("academic", "Academic"),
        ("sports", "Sports"),
        ("arts", "Arts & Culture"),
        ("community", "Community"),
        ("general", "General"),
    ]

    title = models.CharField(max_length=180)
    slug = models.SlugField(unique=True, blank=True, max_length=200)
    category = models.CharField(
        max_length=24, choices=CATEGORY_CHOICES, default="general"
    )
    summary = models.CharField(max_length=260)
    description = models.TextField()
    event_date = models.DateField()
    start_time = models.TimeField(blank=True, null=True)
    end_time = models.TimeField(blank=True, null=True)
    location = models.CharField(max_length=160, default="Main Campus")
    image = models.ImageField(upload_to="events/", blank=True, null=True)
    registration_link = models.URLField(blank=True)
    is_featured = models.BooleanField(default=False)
    is_published = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["event_date", "start_time"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:180]
            slug = base
            counter = 1
            while Event.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        optimize_image_field(self.image)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("school:event_detail", kwargs={"slug": self.slug})

    @property
    def is_upcoming(self):
        return self.event_date >= timezone.localdate()

    def __str__(self):
        return f"{self.title} ({self.event_date})"


class Announcement(models.Model):
    """Dynamic announcements and notices."""

    PRIORITY_CHOICES = [
        ("urgent", "Urgent"),
        ("important", "Important"),
        ("general", "General"),
    ]

    title = models.CharField(max_length=180)
    slug = models.SlugField(unique=True, blank=True, max_length=200)
    priority = models.CharField(
        max_length=20, choices=PRIORITY_CHOICES, default="general"
    )
    category = models.CharField(max_length=60, default="General Notice")
    summary = models.CharField(max_length=260)
    body = models.TextField()
    published_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(blank=True, null=True)
    attachment = models.FileField(upload_to="announcements/", blank=True, null=True)
    is_pinned = models.BooleanField(default=False)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["-is_pinned", "-published_at"]

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:180]
            slug = base
            counter = 1
            while Announcement.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("school:announcement_detail", kwargs={"slug": self.slug})

    def __str__(self):
        return self.title


class AdmissionPageContent(SingletonModel):
    """Dynamic copy and metadata for the Admissions page."""

    overview_eyebrow = models.CharField(max_length=80, default="Join Our School")
    overview_title = models.CharField(
        max_length=180, default="Admissions & Enrollment"
    )
    overview_description = models.TextField(
        default=(
            "We welcome curious, motivated students from diverse backgrounds. "
            "Our admissions team is here to guide your family through every step."
        )
    )
    academic_year = models.CharField(max_length=40, default="2026-2027")
    application_deadline = models.CharField(
        max_length=100, default="Rolling Admissions (Priority: March 31)"
    )

    steps_eyebrow = models.CharField(max_length=80, default="How to Apply")
    steps_title = models.CharField(max_length=160, default="Simple 4-Step Process")

    requirements_eyebrow = models.CharField(max_length=80, default="Checklist")
    requirements_title = models.CharField(
        max_length=160, default="Required Documents & Eligibility"
    )

    fees_eyebrow = models.CharField(max_length=80, default="Tuition & Fees")
    fees_title = models.CharField(
        max_length=160, default="Transparent Annual Fee Structure"
    )
    fees_note = models.TextField(
        default="Sibling discounts and need-based financial aid are available."
    )

    faq_eyebrow = models.CharField(max_length=80, default="Common Questions")
    faq_title = models.CharField(
        max_length=160, default="Frequently Asked Questions"
    )

    form_eyebrow = models.CharField(max_length=80, default="Online Application")
    form_title = models.CharField(
        max_length=160, default="Submit Student Application"
    )
    form_subtitle = models.TextField(
        default=(
            "Complete the form below and our admissions office will contact you "
            "within 2 business days."
        )
    )
    prospectus_pdf = models.FileField(
        upload_to="admissions/",
        blank=True,
        null=True,
        validators=[FileExtensionValidator(["pdf"])],
        help_text="Optional downloadable school prospectus PDF.",
    )
    status_eyebrow = models.CharField(
        max_length=80, default="Admissions Tracker"
    )
    status_title = models.CharField(
        max_length=160, default="Check Application Status"
    )
    status_subtitle = models.TextField(
        default="Enter your application reference code and parent email address."
    )
    status_guide_title = models.CharField(
        max_length=160, default="Finding Your Reference Code"
    )
    status_guide_body = models.TextField(
        default=(
            "After submitting an online application, you receive a unique reference code "
            "(for example, BB-2026-0001) on the confirmation screen and in your confirmation email."
        )
    )

    class Meta:
        verbose_name = "Admission Page Content"
        verbose_name_plural = "Admission Page Content"

    def __str__(self):
        return "Admission Page Content"


class AdmissionStep(models.Model):
    """Dynamic steps in the admissions process."""

    step_number = models.PositiveIntegerField(default=1)
    title = models.CharField(max_length=120)
    description = models.TextField()
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "step_number"]

    def __str__(self):
        return f"Step {self.step_number}: {self.title}"


class AdmissionRequirement(models.Model):
    """Dynamic admission requirements grouped by grade level."""

    grade_level = models.CharField(max_length=80)
    title = models.CharField(max_length=140)
    details = models.TextField(help_text="Enter one requirement per line.")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.grade_level} - {self.title}"

    def detail_list(self):
        return [line.strip() for line in self.details.splitlines() if line.strip()]


class TuitionFee(models.Model):
    """Dynamic tuition & fee schedule."""

    grade_level = models.CharField(max_length=100)
    tuition_amount = models.CharField(max_length=60)
    registration_fee = models.CharField(max_length=60, default="$250")
    billing_cycle = models.CharField(max_length=60, default="Per Academic Year")
    notes = models.CharField(max_length=200, blank=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.grade_level}: {self.tuition_amount}"


class AdmissionFAQ(models.Model):
    """Dynamic frequently asked questions on Admissions page."""

    question = models.CharField(max_length=220)
    answer = models.TextField()
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Admission FAQ"
        verbose_name_plural = "Admission FAQs"
        ordering = ["order", "id"]

    def __str__(self):
        return self.question


class AdmissionApplication(models.Model):
    """Submitted online admission applications."""

    GRADE_CHOICES = [
        ("kindergarten", "Kindergarten"),
        ("grade_1_5", "Elementary (Grades 1-5)"),
        ("grade_6_8", "Middle School (Grades 6-8)"),
        ("grade_9_12", "High School (Grades 9-12)"),
    ]

    GENDER_CHOICES = [
        ("female", "Female"),
        ("male", "Male"),
        ("other", "Prefer not to say"),
    ]

    STATUS_CHOICES = [
        ("submitted", "Submitted"),
        ("review", "Under Review"),
        ("interview", "Interview Scheduled"),
        ("accepted", "Accepted"),
        ("waitlisted", "Waitlisted"),
    ]

    student_first_name = models.CharField(max_length=80)
    student_last_name = models.CharField(max_length=80)
    date_of_birth = models.DateField()
    gender = models.CharField(max_length=20, choices=GENDER_CHOICES)
    applying_grade = models.CharField(max_length=30, choices=GRADE_CHOICES)
    previous_school = models.CharField(max_length=160, blank=True)

    parent_name = models.CharField(max_length=140)
    parent_email = models.EmailField()
    parent_phone = models.CharField(max_length=40)
    address = models.TextField()
    notes = models.TextField(blank=True)

    birth_certificate = models.FileField(
        upload_to="applications/documents/",
        storage=private_media_storage,
        blank=True,
        null=True,
        validators=[FileExtensionValidator(["pdf", "jpg", "jpeg", "png"])],
    )
    academic_transcript = models.FileField(
        upload_to="applications/documents/",
        storage=private_media_storage,
        blank=True,
        null=True,
        validators=[FileExtensionValidator(["pdf", "jpg", "jpeg", "png"])],
    )
    immunization_record = models.FileField(
        upload_to="applications/documents/",
        storage=private_media_storage,
        blank=True,
        null=True,
        validators=[FileExtensionValidator(["pdf", "jpg", "jpeg", "png"])],
    )

    reference_code = models.CharField(
        max_length=32, unique=True, blank=True, editable=False
    )
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="submitted"
    )
    submitted_at = models.DateTimeField(auto_now_add=True)

    # Basic-SMS sync tracking
    sms_student_id = models.CharField(max_length=64, blank=True, editable=False)
    sms_enrollment_num = models.CharField(max_length=64, blank=True, editable=False)
    sms_synced_at = models.DateTimeField(null=True, blank=True, editable=False)
    sms_sync_error = models.TextField(blank=True, editable=False)

    class Meta:
        ordering = ["-submitted_at"]

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        super().save(*args, **kwargs)
        if (is_new or not self.reference_code) and self.pk:
            year = timezone.now().year
            self.reference_code = f"BB-{year}-{self.pk:04d}"
            type(self).objects.filter(pk=self.pk).update(
                reference_code=self.reference_code
            )

    def __str__(self):
        return (
            f"{self.reference_code or 'NEW'} - "
            f"{self.student_first_name} {self.student_last_name} "
            f"({self.get_applying_grade_display()})"
        )


class ContactPageContent(SingletonModel):
    """Dynamic copy for the Contact Us page."""

    info_eyebrow = models.CharField(max_length=80, default="Get in Touch")
    info_title = models.CharField(
        max_length=160, default="We Would Love to Hear From You"
    )
    info_description = models.TextField(
        default=(
            "Have questions about academics, admissions, or campus visits? "
            "Reach out to our team directly or send a message below."
        )
    )
    form_eyebrow = models.CharField(max_length=80, default="Send a Message")
    form_title = models.CharField(max_length=160, default="Contact Inquiry Form")
    form_subtitle = models.TextField(
        default="Our administrative office responds within one school day."
    )
    map_eyebrow = models.CharField(max_length=80, default="Visit Campus")
    map_title = models.CharField(max_length=160, default="Find Us on the Map")
    admissions_card_title = models.CharField(
        max_length=120, default="Admissions & Tours"
    )
    admissions_card_body = models.TextField(
        default=(
            "Looking to enroll your child or check an existing application? "
            "Use our online admissions portal."
        )
    )

    class Meta:
        verbose_name = "Contact Page Content"
        verbose_name_plural = "Contact Page Content"

    def __str__(self):
        return "Contact Page Content"


class ContactMessage(models.Model):
    """Messages submitted via the Contact Us page."""

    name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=40, blank=True)
    subject = models.CharField(max_length=180)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self):
        return f"{self.subject} - {self.name}"


class CampusFacility(models.Model):
    """Dynamic campus facilities showcased on the Home page."""

    title = models.CharField(max_length=120)
    category = models.CharField(max_length=80, default="Campus")
    description = models.TextField()
    icon_name = models.CharField(max_length=40, default="flask")
    image = models.ImageField(upload_to="facilities/", blank=True, null=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Campus Facilities"
        ordering = ["order", "id"]

    def save(self, *args, **kwargs):
        optimize_image_field(self.image)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title


class Achievement(models.Model):
    """Dynamic school awards, rankings, and accreditations."""

    title = models.CharField(max_length=160)
    year = models.CharField(max_length=20, default="2026")
    issuing_body = models.CharField(max_length=140)
    description = models.TextField()
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "-year", "id"]

    def __str__(self):
        return f"{self.title} ({self.year})"


class NewsletterSubscriber(models.Model):
    """Subscribers collected from the Home page newsletter section.

    Uses double opt-in: ``is_confirmed`` only becomes true after the subscriber
    clicks the link in the confirmation email. Every email includes an
    unsubscribe token, as required by CAN-SPAM and GDPR.
    """

    email = models.EmailField(unique=True)
    confirmation_token = models.UUIDField(
        default=uuid.uuid4, editable=False, db_index=True
    )
    unsubscribe_token = models.UUIDField(
        default=uuid.uuid4, editable=False, db_index=True
    )
    is_confirmed = models.BooleanField(default=False)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    unsubscribed_at = models.DateTimeField(null=True, blank=True)
    subscribed_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-subscribed_at"]

    def confirm(self):
        self.is_confirmed = True
        self.is_active = True
        self.confirmed_at = timezone.now()
        self.unsubscribed_at = None
        self.save(
            update_fields=[
                "is_confirmed",
                "is_active",
                "confirmed_at",
                "unsubscribed_at",
            ]
        )

    def unsubscribe(self):
        self.is_active = False
        self.unsubscribed_at = timezone.now()
        self.save(update_fields=["is_active", "unsubscribed_at"])

    def __str__(self):
        return self.email


class ApplicationPayment(models.Model):
    """Optional application fee payment initiated from the admissions flow."""

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("paid", "Paid"),
        ("failed", "Failed"),
        ("abandoned", "Abandoned"),
    ]

    application = models.OneToOneField(
        AdmissionApplication,
        on_delete=models.CASCADE,
        related_name="payment",
    )
    provider = models.CharField(max_length=20, default="paystack")
    reference = models.CharField(max_length=64, unique=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=3, default="USD")
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="pending"
    )
    provider_reference = models.CharField(max_length=120, blank=True)
    checkout_url = models.URLField(blank=True)
    raw_response = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def is_paid(self):
        return self.status == "paid"

    def mark_paid(self, provider_reference="", raw_response=None):
        self.status = "paid"
        self.provider_reference = provider_reference or self.provider_reference
        self.paid_at = timezone.now()
        if raw_response is not None:
            self.raw_response = raw_response
        self.save(
            update_fields=[
                "status",
                "provider_reference",
                "paid_at",
                "raw_response",
            ]
        )

    def __str__(self):
        return f"{self.reference} ({self.get_status_display()})"


class GradeMapping(models.Model):
    """Maps public AdmissionApplication grade levels to basic-sms level/class IDs."""

    applying_grade = models.CharField(
        max_length=30,
        choices=AdmissionApplication.GRADE_CHOICES,
        unique=True,
    )
    sms_level = models.PositiveIntegerField(
        default=1, help_text="Corresponding level number in basic-sms."
    )
    sms_class_id = models.CharField(
        max_length=64,
        blank=True,
        help_text="Optional basic-sms Class UUID to auto-assign.",
    )

    class Meta:
        ordering = ["sms_level"]

    def __str__(self):
        return f"{self.get_applying_grade_display()} -> Level {self.sms_level}"


class ClubActivity(models.Model):
    """Dynamic co-curricular clubs, arts, and athletics on the Home page."""

    CATEGORY_CHOICES = [
        ("stem", "STEM & Tech"),
        ("arts", "Arts & Culture"),
        ("sports", "Athletics"),
        ("leadership", "Leadership & Service"),
    ]

    name = models.CharField(max_length=120)
    category = models.CharField(
        max_length=24, choices=CATEGORY_CHOICES, default="stem"
    )
    schedule = models.CharField(max_length=100, default="Wednesdays, 3:15 PM")
    description = models.TextField()
    icon_name = models.CharField(max_length=40, default="rocket")
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = "Club Activities"
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class DailyScheduleItem(models.Model):
    """Dynamic daily bell/activity schedule displayed on the Home page."""

    time_range = models.CharField(max_length=60)
    activity = models.CharField(max_length=120)
    division = models.CharField(max_length=80, default="All Grades")
    description = models.CharField(max_length=220, blank=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "id"]

    def __str__(self):
        return f"{self.time_range} - {self.activity}"


class PartnerLogo(models.Model):
    """Dynamic accreditations and community partners displayed on the Home page."""

    name = models.CharField(max_length=140)
    category = models.CharField(max_length=80, default="Accreditation")
    website_url = models.URLField(blank=True)
    logo = models.ImageField(upload_to="partners/", blank=True, null=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "name"]

    def save(self, *args, **kwargs):
        optimize_image_field(self.logo)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name
