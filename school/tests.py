import io
import json
from datetime import date, timedelta
from unittest.mock import patch

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape

from .services.basic_sms import sync_application_to_basic_sms

from .models import (
    AdmissionApplication,
    Announcement,
    ContactMessage,
    Event,
    NewsletterSubscriber,
    SiteSettings,
)


class SchoolWebsiteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_school_data")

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
        self.assertContains(sub_response, "Thank you for subscribing")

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

        robots_resp = self.client.get("/robots.txt")
        self.assertEqual(robots_resp.status_code, 200)
        self.assertContains(robots_resp, "Disallow: /admin/")
        self.assertContains(robots_resp, "Sitemap:")
        self.assertContains(robots_resp, "/sitemap.xml")

        home_resp = self.client.get(reverse("school:home"))
        self.assertContains(home_resp, '<link rel="canonical"')
        self.assertContains(home_resp, 'name="twitter:card"')
        self.assertContains(home_resp, '"@type": "School"')

        event = Event.objects.first()
        ev_resp = self.client.get(event.get_absolute_url())
        self.assertContains(ev_resp, '"@type": "Event"')

        notice = Announcement.objects.first()
        ann_resp = self.client.get(notice.get_absolute_url())
        self.assertContains(ann_resp, '"@type": "NewsArticle"')

    def test_home_5_additional_dynamic_sections(self):
        response = self.client.get(reverse("school:home"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="principal-message"')
        self.assertContains(response, "Robotics &amp; Coding Guild")
        self.assertContains(response, "Morning Arrival &amp; Advisory")
        self.assertContains(response, "National STEM Alliance")
        self.assertContains(response, 'id="visit-campus"')
