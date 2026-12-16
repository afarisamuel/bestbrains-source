import io
import json
import re
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape

from .models import (
    AcademicProgram,
    AdmissionApplication,
    Announcement,
    ApplicationPayment,
    ContactMessage,
    Event,
    NewsletterSubscriber,
    SiteSettings,
    StaffMember,
)
from .services.basic_sms import sync_application_to_basic_sms


class SchoolWebsiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_school_data")

    def setUp(self):
        cache.clear()

    def test_all_primary_pages_render(self):
        url_names = [
            "school:home",
            "school:about",
            "school:gallery",
            "school:events",
            "school:announcements",
            "school:admissions",
            "school:contact",
        ]
        for name in url_names:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 200, f"Failed for {name}")
            self.assertContains(response, "Best Brains Future Island Preparatory School")

    def test_dynamic_site_settings_reflect_in_templates(self):
        settings = SiteSettings.load()
        settings.school_name = "Horizon Scholars Academy"
        settings.admissions_badge_text = "Enroll Fall 2027"
        settings.save()

        response = self.client.get(reverse("school:home"))
        self.assertContains(response, "Horizon Scholars Academy")
        self.assertContains(response, "Enroll Fall 2027")

    def test_default_logo_and_favicon_are_served(self):
        response = self.client.get(reverse("school:home"))
        self.assertContains(response, "img/logo.png")
        self.assertContains(response, "img/favicon.png")

    def test_event_and_announcement_detail_pages(self):
        event = Event.objects.first()
        response = self.client.get(event.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, escape(event.title))

        announcement = Announcement.objects.first()
        response = self.client.get(announcement.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, escape(announcement.title))

    def test_gallery_and_announcement_filtering(self):
        response = self.client.get(reverse("school:gallery"), {"category": "academics"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Annual Robotics Showcase")

        response = self.client.get(reverse("school:announcements"), {"q": "Admissions"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Priority Admissions Deadline")

    def test_events_timeframe_filter(self):
        Event.objects.create(
            title="Past Graduation Ceremony",
            category="academic",
            summary="Celebrating our graduating class.",
            description="Past event description.",
            event_date=timezone.localdate() - timedelta(days=10),
        )
        response = self.client.get(reverse("school:events"), {"timeframe": "past"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Past Graduation Ceremony")

    def test_contact_form_submission(self):
        response = self.client.post(
            reverse("school:contact"),
            {
                "name": "Alex Morgan",
                "email": "alex@example.com",
                "phone": "555-0102",
                "subject": "Campus Tour Request",
                "message": "We would like to visit next Tuesday.",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(ContactMessage.objects.count(), 1)
        self.assertContains(response, "Your message has been received")

    def test_admission_application_submission(self):
        response = self.client.post(
            reverse("school:admissions"),
            {
                "student_first_name": "Maya",
                "student_last_name": "Patel",
                "date_of_birth": date(2015, 5, 14).isoformat(),
                "gender": "female",
                "applying_grade": "grade_6_8",
                "previous_school": "Oakridge Elementary",
                "parent_name": "Rohan Patel",
                "parent_email": "rohan@example.com",
                "parent_phone": "555-0199",
                "address": "45 Maple Street, Oakridge",
                "notes": "Interested in robotics club.",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(AdmissionApplication.objects.count(), 1)
        self.assertContains(response, "submitted successfully")

    def test_home_new_sections_and_newsletter_subscription(self):
        home_response = self.client.get(reverse("school:home"))
        self.assertEqual(home_response.status_code, 200)
        self.assertContains(home_response, "STEM &amp; Robotics Innovation Lab")
        self.assertContains(home_response, "National STEM Excellence School")
        self.assertContains(home_response, "Intellectual Curiosity")

        sub_response = self.client.post(
            reverse("school:home"),
            {"newsletter_email": "family@example.com"},
            follow=True,
        )
        self.assertEqual(sub_response.status_code, 200)
        self.assertEqual(NewsletterSubscriber.objects.count(), 1)
        subscriber = NewsletterSubscriber.objects.get()
        self.assertFalse(subscriber.is_confirmed)
        self.assertEqual(len(mail.outbox), 1)
        self.assertContains(sub_response, "Check your inbox and click the confirmation link")

    def test_event_ics_calendar_export(self):
        event = Event.objects.first()
        response = self.client.get(
            reverse("school:event_ics", kwargs={"slug": event.slug})
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "text/calendar")
        self.assertIn("BEGIN:VEVENT", response.content.decode())
        self.assertIn(event.title, response.content.decode())

    def test_admission_reference_code_and_status_lookup(self):
        self.client.post(
            reverse("school:admissions"),
            {
                "student_first_name": "Liam",
                "student_last_name": "O'Connor",
                "date_of_birth": date(2016, 3, 22).isoformat(),
                "gender": "male",
                "applying_grade": "grade_1_5",
                "parent_name": "Claire O'Connor",
                "parent_email": "claire@example.com",
                "parent_phone": "555-0144",
                "address": "88 Pine Ave",
            },
        )
        app = AdmissionApplication.objects.get(parent_email="claire@example.com")
        self.assertTrue(app.reference_code.startswith("BB-"))

        status_resp = self.client.post(
            reverse("school:admission_status"),
            {"reference_code": app.reference_code, "parent_email": "claire@example.com"},
        )
        self.assertEqual(status_resp.status_code, 200)
        self.assertContains(status_resp, app.reference_code)
        self.assertContains(status_resp, "Submitted")

    def test_honeypot_blocks_spam_submissions(self):
        self.client.post(
            reverse("school:contact"),
            {
                "name": "Bot",
                "email": "bot@example.com",
                "subject": "Spam",
                "message": "Buy now",
                "website": "https://spam.example.com",
            },
        )
        self.assertEqual(ContactMessage.objects.count(), 0)

    def test_expired_announcement_hidden(self):
        Announcement.objects.create(
            title="Expired Notice",
            priority="general",
            category="General",
            summary="Should not appear.",
            body="Expired body.",
            expires_at=timezone.now() - timedelta(days=1),
        )
        response = self.client.get(reverse("school:announcements"))
        self.assertNotContains(response, "Expired Notice")

    @override_settings(
        BASIC_SMS_URL="http://localhost:8080",
        BASIC_SMS_MASTER_API_KEY="bsms_master_test_key",
        BASIC_SMS_TENANT_SUBDOMAIN="bestbrains",
    )
    def test_sync_application_to_basic_sms(self):
        app = AdmissionApplication.objects.create(
            student_first_name="Kofi",
            student_last_name="Mensah",
            date_of_birth=date(2014, 8, 10),
            gender="male",
            applying_grade="grade_6_8",
            previous_school="Oakridge Prep",
            parent_name="Abena Mensah",
            parent_email="abena@example.com",
            parent_phone="555-0188",
            address="12 Cedar Road",
            status="accepted",
        )

        mock_body = json.dumps(
            {
                "id": "11111111-1111-1111-1111-111111111111",
                "enrollment_num": "BB-2026-0099",
            }
        ).encode("utf-8")

        class MockResponse(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with patch("urllib.request.urlopen", return_value=MockResponse(mock_body)) as mock_open:
            ok, msg = sync_application_to_basic_sms(app, confirm_different_child=True)

        self.assertTrue(ok, msg)
        req_arg = mock_open.call_args[0][0]
        self.assertIn("confirm_different_child=true", req_arg.full_url)
        self.assertEqual(req_arg.get_header("X-master-api-key"), "bsms_master_test_key")
        self.assertEqual(req_arg.get_header("X-tenant-subdomain"), "bestbrains")
        self.assertEqual(req_arg.get_header("X-integration-source"), "bestbrains-web")
        sent_payload = json.loads(req_arg.data.decode("utf-8"))
        self.assertEqual(sent_payload["level"], 3)
        app.refresh_from_db()
        self.assertEqual(app.sms_student_id, "11111111-1111-1111-1111-111111111111")
        self.assertEqual(app.sms_enrollment_num, "BB-2026-0099")
        self.assertIsNotNone(app.sms_synced_at)

        # Verify enrollment number appears on the status lookup page
        status_resp = self.client.post(
            reverse("school:admission_status"),
            {"reference_code": app.reference_code, "parent_email": "abena@example.com"},
        )
        self.assertContains(status_resp, "BB-2026-0099")

    @override_settings(
        BASIC_SMS_URL="http://localhost:8080",
        BASIC_SMS_MASTER_API_KEY="bsms_master_test_key",
    )
    def test_retry_failed_sms_sync_command(self):
        app = AdmissionApplication.objects.create(
            student_first_name="Ama",
            student_last_name="Boateng",
            date_of_birth=date(2015, 2, 1),
            gender="female",
            applying_grade="grade_1_5",
            parent_name="Yaw Boateng",
            parent_email="yaw@example.com",
            parent_phone="555-0177",
            address="5 Oak Lane",
            status="accepted",
        )
        mock_body = json.dumps(
            {"id": "22222222-2222-2222-2222-222222222222", "enrollment_num": "BB-2026-0100"}
        ).encode("utf-8")

        class MockResponse(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        with patch("urllib.request.urlopen", return_value=MockResponse(mock_body)):
            call_command("retry_failed_sms_sync")

        app.refresh_from_db()
        self.assertEqual(app.sms_enrollment_num, "BB-2026-0100")

    def test_home_hero_carousel_has_5_slides(self):
        response = self.client.get(reverse("school:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="heroCarousel"')
        self.assertContains(response, 'data-bs-slide-to="4"')
        self.assertContains(response, "98% University Acceptance &amp; Global Readiness")

    def test_sitemap_and_robots_txt(self):
        sitemap_resp = self.client.get("/sitemap.xml")
        self.assertEqual(sitemap_resp.status_code, 200)
        self.assertContains(sitemap_resp, "/admissions/")
        program = AcademicProgram.objects.first()
        self.assertContains(sitemap_resp, program.get_absolute_url())
        member = StaffMember.objects.first()
        self.assertContains(sitemap_resp, member.get_absolute_url())
        # Utility pages stay out of the sitemap.
        self.assertNotContains(sitemap_resp, "/admissions/status/")

        robots_resp = self.client.get("/robots.txt")
        self.assertEqual(robots_resp.status_code, 200)
        self.assertContains(robots_resp, "Disallow: /admin/")
        self.assertContains(robots_resp, "Disallow: /admissions/status/")
        self.assertContains(robots_resp, "Disallow: /admissions/pay/")
        self.assertContains(robots_resp, "Disallow: /healthz/")
        self.assertContains(robots_resp, "Sitemap:")
        self.assertContains(robots_resp, "/sitemap.xml")

        home_resp = self.client.get(reverse("school:home"))
        self.assertContains(home_resp, '<link rel="canonical"')
        self.assertContains(home_resp, 'name="twitter:card"')
        self.assertContains(home_resp, '"@type":"School"')

        event = Event.objects.first()
        ev_resp = self.client.get(event.get_absolute_url())
        self.assertContains(ev_resp, '"@type": "Event"')

        notice = Announcement.objects.first()
        ann_resp = self.client.get(notice.get_absolute_url())
        self.assertContains(ann_resp, '"@type": "NewsArticle"')

    @staticmethod
    def _json_ld_payloads(response):
        html = response.content.decode()
        return [json.loads(chunk) for chunk in re.findall(
            r'<script type="application/ld\+json">(.*?)</script>', html, re.S
        )]

    @staticmethod
    def _meta_description(response):
        match = re.search(
            r'<meta name="description" content="([^"]*)"',
            response.content.decode(),
        )
        return match.group(1) if match else ""

    def test_seo_head_tags_and_unique_descriptions(self):
        home_resp = self.client.get(reverse("school:home"))
        self.assertContains(home_resp, '<link rel="canonical" href="http://testserver/">')
        self.assertContains(home_resp, 'property="og:image" content="http://testserver/static/img/og-image.jpg"')
        self.assertContains(home_resp, 'name="twitter:image"')
        # Exactly one <h1> on the home page (other hero slides are <h2>).
        self.assertEqual(home_resp.content.decode().count("<h1"), 1)

        payloads = self._json_ld_payloads(home_resp)
        graph_types = [
            entity.get("@type")
            for payload in payloads
            for entity in payload.get("@graph", [])
        ]
        self.assertIn("WebSite", graph_types)
        self.assertIn("School", graph_types)
        self.assertIn("FAQPage", [p.get("@type") for p in payloads])

        about_resp = self.client.get(reverse("school:about"))
        self.assertNotEqual(
            self._meta_description(home_resp), self._meta_description(about_resp)
        )
        self.assertIn("heritage", self._meta_description(about_resp))

    def test_seo_detail_page_structured_data(self):
        program = AcademicProgram.objects.first()
        resp = self.client.get(program.get_absolute_url())
        types = [p.get("@type") for p in self._json_ld_payloads(resp)]
        self.assertIn("Course", types)
        self.assertIn("BreadcrumbList", types)

        member = StaffMember.objects.first()
        resp = self.client.get(member.get_absolute_url())
        types = [p.get("@type") for p in self._json_ld_payloads(resp)]
        self.assertIn("Person", types)
        self.assertIn("BreadcrumbList", types)

    def test_seo_noindex_utility_pages_and_pagination_canonical(self):
        status_resp = self.client.get(reverse("school:admission_status"))
        self.assertContains(status_resp, 'content="noindex, nofollow"')

        from .models import GalleryItem

        GalleryItem.objects.bulk_create(
            [GalleryItem(title=f"Extra photo {i}") for i in range(10)]
        )
        page2_resp = self.client.get(reverse("school:gallery"), {"page": 2})
        self.assertContains(page2_resp, 'content="noindex, follow"')
        self.assertContains(
            page2_resp, '<link rel="canonical" href="http://testserver/gallery/?page=2">'
        )

    @override_settings(
        GOOGLE_SITE_VERIFICATION="test-google-token",
        GOOGLE_ANALYTICS_ID="G-TEST12345",
    )
    def test_seo_verification_and_analytics_render_when_configured(self):
        response = self.client.get(reverse("school:home"))
        self.assertContains(
            response, 'name="google-site-verification" content="test-google-token"'
        )
        self.assertContains(response, "googletagmanager.com/gtag/js?id=G-TEST12345")

    def test_home_5_additional_dynamic_sections(self):
        response = self.client.get(reverse("school:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="principal-message"')
        self.assertContains(response, "Robotics &amp; Coding Guild")
        self.assertContains(response, "Morning Arrival &amp; Advisory")
        self.assertContains(response, "National STEM Alliance")
        self.assertContains(response, 'id="visit-campus"')

    # ------------------------------------------------------------------
    # Newsletter, rate limiting, and privacy
    # ------------------------------------------------------------------

    def test_newsletter_double_opt_in_and_unsubscribe(self):
        self.client.post(
            reverse("school:home"), {"newsletter_email": "parent@example.com"}
        )
        subscriber = NewsletterSubscriber.objects.get()
        self.assertFalse(subscriber.is_confirmed)

        confirm = self.client.get(
            reverse(
                "school:newsletter_confirm",
                kwargs={"token": subscriber.confirmation_token},
            )
        )
        self.assertEqual(confirm.status_code, 200)
        subscriber.refresh_from_db()
        self.assertTrue(subscriber.is_confirmed)
        self.assertIsNotNone(subscriber.confirmed_at)

        page = self.client.get(
            reverse(
                "school:newsletter_unsubscribe",
                kwargs={"token": subscriber.unsubscribe_token},
            )
        )
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "Unsubscribe from our newsletter")

        self.client.post(
            reverse(
                "school:newsletter_unsubscribe",
                kwargs={"token": subscriber.unsubscribe_token},
            )
        )
        subscriber.refresh_from_db()
        self.assertFalse(subscriber.is_active)
        self.assertIsNotNone(subscriber.unsubscribed_at)

    def test_contact_rate_limit_blocks_sixth_submission(self):
        payload = {
            "name": "Rate Limited",
            "email": "rate@example.com",
            "subject": "Hello",
            "message": "Testing the limiter.",
        }
        for _ in range(5):
            response = self.client.post(reverse("school:contact"), payload)
            self.assertEqual(response.status_code, 302)
        blocked = self.client.post(reverse("school:contact"), payload)
        self.assertEqual(blocked.status_code, 429)
        self.assertContains(blocked, "Please Slow Down", status_code=429)

    def test_contact_form_notifies_staff(self):
        response = self.client.post(
            reverse("school:contact"),
            {
                "name": "Jordan Lee",
                "email": "jordan@example.com",
                "subject": "Tour request",
                "message": "Can we visit?",
            },
            follow=True,
        )
        self.assertEqual(response.status_code, 200)
        recipients = [address for message in mail.outbox for address in message.to]
        self.assertIn("jordan@example.com", recipients)
        self.assertIn("admissions@bestbrains.edu", recipients)

    def test_private_document_requires_staff_and_streams_file(self):
        application = AdmissionApplication.objects.create(
            student_first_name="Private",
            student_last_name="Document",
            date_of_birth=date(2014, 2, 2),
            gender="female",
            applying_grade="grade_6_8",
            parent_name="Parent Example",
            parent_email="private@example.com",
            parent_phone="555-0000",
            address="1 Test Way",
            birth_certificate=SimpleUploadedFile(
                "birth.pdf", b"%PDF-1.4 private", content_type="application/pdf"
            ),
        )
        self.addCleanup(application.birth_certificate.delete, save=False)

        url = reverse(
            "school:application_document",
            kwargs={"pk": application.pk, "field": "birth_certificate"},
        )
        anonymous = self.client.get(url)
        self.assertEqual(anonymous.status_code, 302)

        staff = get_user_model().objects.create_user(
            username="staff", password="pw", is_staff=True
        )
        self.client.force_login(staff)
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        content = b"".join(response.streaming_content)
        self.assertIn(b"%PDF-1.4 private", content)
        self.assertIn("attachment", response["Content-Disposition"])

    def test_application_document_rejects_unknown_field(self):
        application = AdmissionApplication.objects.create(
            student_first_name="Field",
            student_last_name="Check",
            date_of_birth=date(2014, 2, 2),
            gender="male",
            applying_grade="grade_1_5",
            parent_name="Parent",
            parent_email="field@example.com",
            parent_phone="555-0001",
            address="2 Test Way",
        )
        staff = get_user_model().objects.create_user(
            username="staff2", password="pw", is_staff=True
        )
        self.client.force_login(staff)
        response = self.client.get(
            reverse(
                "school:application_document",
                kwargs={"pk": application.pk, "field": "notes"},
            )
        )
        self.assertEqual(response.status_code, 404)

    # ------------------------------------------------------------------
    # Validation, SEO, and new pages
    # ------------------------------------------------------------------

    def test_future_date_of_birth_is_rejected(self):
        response = self.client.post(
            reverse("school:admissions"),
            {
                "student_first_name": "Future",
                "student_last_name": "Child",
                "date_of_birth": (timezone.localdate() + timedelta(days=30)).isoformat(),
                "gender": "other",
                "applying_grade": "kindergarten",
                "parent_name": "Parent",
                "parent_email": "future@example.com",
                "parent_phone": "555-0002",
                "address": "3 Test Way",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Date of birth cannot be in the future")
        self.assertEqual(AdmissionApplication.objects.count(), 0)

    def test_program_and_staff_detail_pages(self):
        from .models import AcademicProgram, StaffMember

        program = AcademicProgram.objects.first()
        response = self.client.get(program.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, escape(program.title))

        member = StaffMember.objects.first()
        response = self.client.get(member.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, escape(member.name))

    def test_filtered_gallery_is_noindex(self):
        response = self.client.get(reverse("school:gallery"), {"category": "academics"})
        self.assertContains(response, 'content="noindex, follow"')

    def test_health_endpoint(self):
        response = self.client.get(reverse("school:healthz"))
        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"status": "ok"})
        self.assertEqual(response["X-Robots-Tag"], "noindex, nofollow")

    def test_brand_colour_contrast_validation(self):
        settings_obj = SiteSettings.load()
        settings_obj.primary_color = "#FFFF00"
        with self.assertRaises(ValidationError):
            settings_obj.full_clean()

    def test_ics_escapes_special_characters_and_uses_utc(self):
        event = Event.objects.create(
            title="Science, Arts; Fair",
            category="academic",
            summary="Hands-on, all day; open to families.",
            description="Details",
            event_date=timezone.localdate() + timedelta(days=3),
        )
        response = self.client.get(
            reverse("school:event_ics", kwargs={"slug": event.slug})
        )
        body = response.content.decode()
        self.assertIn("SUMMARY:Science\\, Arts\\; Fair", body)
        self.assertIn("DTSTART:", body)
        self.assertTrue(body.rstrip().endswith("END:VCALENDAR"))

    def test_admin_dashboard_shows_school_overview(self):
        admin_user = get_user_model().objects.create_superuser(
            username="admin", password="pw", email="admin@example.com"
        )
        self.client.force_login(admin_user)
        response = self.client.get(reverse("admin:index"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "New applications")
        self.assertContains(response, "Unread inquiries")


class PaymentTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_school_data")

    def setUp(self):
        cache.clear()

    def _application(self):
        return AdmissionApplication.objects.create(
            student_first_name="Paying",
            student_last_name="Family",
            date_of_birth=date(2013, 6, 1),
            gender="female",
            applying_grade="grade_6_8",
            parent_name="Guardian",
            parent_email="pay@example.com",
            parent_phone="555-0100",
            address="9 Money Road",
        )

    def _login_application(self, application):
        session = self.client.session
        session["application_reference"] = application.reference_code
        session.save()

    @staticmethod
    def _response(body):
        class MockResponse(io.BytesIO):
            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        return MockResponse(json.dumps(body).encode("utf-8"))

    @override_settings(
        PAYMENT_PROVIDER="paystack",
        PAYSTACK_SECRET_KEY="sk_test_paystack",
        APPLICATION_FEE_AMOUNT="25.00",
        APPLICATION_FEE_CURRENCY="USD",
    )
    def test_paystack_checkout_then_verified_callback(self):
        application = self._application()
        self._login_application(application)

        init_body = {
            "status": True,
            "data": {
                "authorization_url": "https://checkout.paystack.com/abc123",
                "reference": "pay-ref-1",
            },
        }
        with patch(
            "school.services.payments.urllib.request.urlopen",
            return_value=self._response(init_body),
        ):
            response = self.client.post(reverse("school:payment_start"))

        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, "https://checkout.paystack.com/abc123")
        payment = ApplicationPayment.objects.get(application=application)
        self.assertEqual(payment.status, "pending")
        self.assertEqual(payment.amount, Decimal("25.00"))

        verify_body = {
            "status": True,
            "data": {"status": "success", "reference": "pay-ref-1"},
        }
        with patch(
            "school.services.payments.urllib.request.urlopen",
            return_value=self._response(verify_body),
        ):
            callback = self.client.get(
                reverse("school:payment_callback"),
                {"reference": payment.reference},
            )
        self.assertEqual(callback.status_code, 302)
        payment.refresh_from_db()
        self.assertEqual(payment.status, "paid")
        self.assertIsNotNone(payment.paid_at)

    @override_settings(APPLICATION_FEE_AMOUNT="0", PAYMENT_PROVIDER="")
    def test_submitted_page_hides_payment_when_disabled(self):
        application = self._application()
        self._login_application(application)
        response = self.client.get(reverse("school:admission_submitted"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, application.reference_code)
        self.assertNotContains(response, "Application fee</h3>")

    def test_unfold_admin_dashboard_kpis(self):
        from django.contrib.auth.models import User

        admin_user = User.objects.create_superuser(
            username="unfoldadmin", email="admin@bestbrains.edu", password="Password123!"
        )
        self.client.force_login(admin_user)
        response = self.client.get("/admin/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "New applications")
        self.assertContains(response, "Unread inquiries")
        self.assertContains(response, "Upcoming Events")
        self.assertContains(response, "Newsletter Subscribers")

