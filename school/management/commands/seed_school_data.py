from datetime import date, time, timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from school.models import (
    AboutPageContent,
    AcademicProgram,
    Achievement,
    AdmissionFAQ,
    AdmissionPageContent,
    AdmissionRequirement,
    AdmissionStep,
    Announcement,
    CampusFacility,
    ClubActivity,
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
    PageHeader,
    PartnerLogo,
    SchoolStat,
    SiteSettings,
    StaffMember,
    Testimonial,
    TuitionFee,
)


class Command(BaseCommand):
    help = "Seeds initial dynamic content for all pages of the school website."

    def handle(self, *args, **options):
        SiteSettings.load()
        HomePageContent.load()
        AboutPageContent.load()
        AdmissionPageContent.load()
        ContactPageContent.load()

        # Navigation links
        nav_defaults = [
            ("Home", "/", "header", 1),
            ("About", "/about/", "header", 2),
            ("Gallery", "/gallery/", "header", 3),
            ("Events", "/events/", "header", 4),
            ("Announcements", "/announcements/", "header", 5),
            ("Admissions", "/admissions/", "header", 6),
            ("Contact Us", "/contact/", "header", 7),
            ("Home", "/", "footer_quick", 1),
            ("About Us", "/about/", "footer_quick", 2),
            ("Campus Gallery", "/gallery/", "footer_quick", 3),
            ("Contact Us", "/contact/", "footer_quick", 4),
            ("Upcoming Events", "/events/", "footer_resources", 1),
            ("Announcements", "/announcements/", "footer_resources", 2),
            ("Admissions & Tuition", "/admissions/", "footer_resources", 3),
            ("Admin Portal", "/admin/", "footer_resources", 4),
        ]
        for label, url, location, order in nav_defaults:
            NavLink.objects.get_or_create(
                label=label,
                location=location,
                defaults={"url": url, "order": order, "is_active": True},
            )

        # Page headers
        headers = [
            (
                "about",
                "Who We Are",
                "About Best Brains Future Island Preparatory School",
                "Our heritage, leadership, core values, and dedicated faculty.",
            ),
            (
                "gallery",
                "Campus Life",
                "School Photo Gallery",
                "Explore student life across classrooms, science labs, arts, and athletics.",
            ),
            (
                "events",
                "Campus Calendar",
                "Events & Activities",
                "Upcoming academic showcases, parent evenings, and athletic fixtures.",
            ),
            (
                "announcements",
                "Notice Board",
                "Official Announcements",
                "Important updates, term circulars, and school-wide reminders.",
            ),
            (
                "admissions",
                "Join Our Community",
                "Admissions & Enrollment",
                "Everything you need to know about applying, tuition, and enrollment.",
            ),
            (
                "contact",
                "Get in Touch",
                "Contact Our School",
                "Reach our admissions office, schedule a tour, or send us a message.",
            ),
        ]
        for slug, eyebrow, title, subtitle in headers:
            PageHeader.objects.get_or_create(
                page_slug=slug,
                defaults={
                    "eyebrow": eyebrow,
                    "title": title,
                    "subtitle": subtitle,
                },
            )

        # Hero slides (5 dynamic slides)
        hero_slides_data = [
            {
                "eyebrow": "Admissions Open 2026-2027",
                "title": "Inspiring Curious Minds for a Changing World",
                "subtitle": (
                    "A supportive K-12 learning environment blending STEM innovation, "
                    "humanities, arts, and character leadership."
                ),
                "cta_primary_text": "Apply Now",
                "cta_primary_url": "/admissions/#apply",
                "cta_secondary_text": "Explore Our Story",
                "cta_secondary_url": "/about/",
                "order": 1,
            },
            {
                "eyebrow": "Holistic Excellence",
                "title": "Small Classes, Dedicated Mentors, Big Dreams",
                "subtitle": (
                    "With a 10:1 student-teacher ratio, every learner receives "
                    "personalized guidance to reach their full potential."
                ),
                "cta_primary_text": "Upcoming Events",
                "cta_primary_url": "/events/",
                "cta_secondary_text": "Contact Admissions",
                "cta_secondary_url": "/contact/",
                "order": 2,
            },
            {
                "eyebrow": "STEM & Robotics",
                "title": "Hands-On Labs Built for Young Inventors",
                "subtitle": (
                    "From coding and 3D prototyping to regional robotics championships, "
                    "students learn by designing and building."
                ),
                "cta_primary_text": "Campus Gallery",
                "cta_primary_url": "/gallery/",
                "cta_secondary_text": "View Programs",
                "cta_secondary_url": "/#programs",
                "order": 3,
            },
            {
                "eyebrow": "Arts & Athletics",
                "title": "Where Creativity Meets Teamwork on Every Stage",
                "subtitle": (
                    "Over 35 clubs, performing arts ensembles, and varsity sports "
                    "help students discover confidence beyond the classroom."
                ),
                "cta_primary_text": "Explore Campus Life",
                "cta_primary_url": "/gallery/",
                "cta_secondary_text": "About Us",
                "cta_secondary_url": "/about/",
                "order": 4,
            },
            {
                "eyebrow": "Future Ready",
                "title": "98% University Acceptance & Global Readiness",
                "subtitle": (
                    "Dedicated college counseling, AP pathways, and capstone research "
                    "prepare graduates to thrive anywhere in the world."
                ),
                "cta_primary_text": "Start Application",
                "cta_primary_url": "/admissions/#apply",
                "cta_secondary_text": "Check Status",
                "cta_secondary_url": "/admissions/status/",
                "order": 5,
            },
        ]
        for slide_data in hero_slides_data:
            HeroSlide.objects.get_or_create(
                title=slide_data["title"], defaults=slide_data
            )

        # Stats
        if not SchoolStat.objects.exists():
            for idx, (val, label, icon) in enumerate(
                [
                    ("98%", "University Acceptance", "award"),
                    ("10:1", "Student-Teacher Ratio", "users"),
                    ("35+", "Clubs & Athletics", "globe"),
                    ("22+", "Years of Excellence", "book"),
                ],
                start=1,
            ):
                SchoolStat.objects.create(
                    value=val, label=label, icon_name=icon, order=idx
                )

        # Academic programs
        if not AcademicProgram.objects.exists():
            AcademicProgram.objects.create(
                title="Elementary School",
                grade_range="Grades K - 5",
                description="Foundational literacy, numeracy, inquiry-based science, and joyful creativity.",
                highlights="Phonics & reading workshops\nHands-on STEM & robotics\nMusic, visual arts, and PE",
                order=1,
            )
            AcademicProgram.objects.create(
                title="Middle School",
                grade_range="Grades 6 - 8",
                description="Building analytical thinking, collaborative research, and personal responsibility.",
                highlights="Honors math & lab sciences\nDebate, coding, and world languages\nLeadership & advisory groups",
                order=2,
            )
            AcademicProgram.objects.create(
                title="High School",
                grade_range="Grades 9 - 12",
                description="Rigorous college-preparatory curriculum with AP/Honors pathways and career mentoring.",
                highlights="AP STEM & Humanities tracks\n1-on-1 university counseling\nCapstone research & internships",
                order=3,
            )

        # Testimonials
        if not Testimonial.objects.exists():
            Testimonial.objects.create(
                quote="The teachers truly know our daughter and challenge her to think deeply while feeling supported.",
                author_name="Priya Nair",
                author_role="Parent, Grade 7",
                order=1,
            )
            Testimonial.objects.create(
                quote="Best Brains prepared me not just for university academics, but for leading teams with confidence.",
                author_name="Marcus Chen",
                author_role="Alumnus, Class of 2024",
                order=2,
            )
            Testimonial.objects.create(
                quote="From robotics club to the spring musical, there is a place for every student to shine.",
                author_name="David & Sarah Ortiz",
                author_role="Parents, Grades 4 & 9",
                order=3,
            )

        # Core values & Staff
        if not CoreValue.objects.exists():
            for idx, (title, desc) in enumerate(
                [
                    ("Intellectual Curiosity", "We ask bold questions and celebrate thoughtful discovery."),
                    ("Integrity & Kindness", "Character and empathy sit at the heart of every classroom."),
                    ("Community Partnership", "Families, educators, and students grow together."),
                ],
                start=1,
            ):
                CoreValue.objects.create(title=title, description=desc, order=idx)

        if not StaffMember.objects.exists():
            StaffMember.objects.create(
                name="Dr. Elena Vance",
                role="Principal & Head of School",
                department="Administration",
                bio="Ed.D. in Educational Leadership with 18 years leading K-12 academic innovation.",
                is_leadership=True,
                order=1,
            )
            StaffMember.objects.create(
                name="Mr. Samuel Okafor",
                role="Vice Principal of Academics",
                department="Curriculum",
                bio="Specializes in STEM curriculum design and student-centered assessment.",
                is_leadership=True,
                order=2,
            )
            StaffMember.objects.create(
                name="Ms. Claire Bennett",
                role="Director of Admissions",
                department="Admissions",
                bio="Guides prospective families through campus tours, assessments, and enrollment.",
                is_leadership=True,
                order=3,
            )
            StaffMember.objects.create(
                name="Mr. Daniel Kim",
                role="Lead Science & Robotics Teacher",
                department="Science",
                bio="Coaches the regional award-winning robotics team.",
                is_leadership=False,
                order=4,
            )
            StaffMember.objects.create(
                name="Mrs. Sofia Alvarez",
                role="Head of Humanities",
                department="English & History",
                bio="Passionate about literature, rhetoric, and civic engagement.",
                is_leadership=False,
                order=5,
            )

        # Gallery categories & items
        cat_academics, _ = GalleryCategory.objects.get_or_create(
            slug="academics", defaults={"name": "Academics & Labs", "order": 1}
        )
        cat_arts, _ = GalleryCategory.objects.get_or_create(
            slug="arts-sports", defaults={"name": "Arts & Sports", "order": 2}
        )
        cat_events, _ = GalleryCategory.objects.get_or_create(
            slug="campus-events", defaults={"name": "Campus Events", "order": 3}
        )
        if not GalleryItem.objects.exists():
            GalleryItem.objects.create(
                title="Annual Robotics Showcase",
                category=cat_academics,
                caption="Middle and high school teams demonstrating autonomous bots.",
                taken_date=date.today() - timedelta(days=30),
                is_featured=True,
                order=1,
            )
            GalleryItem.objects.create(
                title="Spring Performing Arts Night",
                category=cat_arts,
                caption="Student orchestra and drama ensemble on the main auditorium stage.",
                taken_date=date.today() - timedelta(days=45),
                is_featured=True,
                order=2,
            )
            GalleryItem.objects.create(
                title="Inter-House Track & Field Day",
                category=cat_arts,
                caption="Students cheering on relay teams during our annual athletics festival.",
                taken_date=date.today() - timedelta(days=60),
                is_featured=True,
                order=3,
            )
            GalleryItem.objects.create(
                title="Community Science Fair",
                category=cat_events,
                caption="Families exploring 60+ student-led environmental and chemistry projects.",
                taken_date=date.today() - timedelta(days=15),
                is_featured=True,
                order=4,
            )

        # Events
        today = timezone.localdate()
        if not Event.objects.exists():
            Event.objects.create(
                title="Spring Open House & Campus Tour",
                category="community",
                summary="Meet our principal, tour classrooms, and learn about 2026-2027 admissions.",
                description=(
                    "Prospective families are invited to explore our campus, meet division heads, "
                    "and observe live STEM and arts demonstrations."
                ),
                event_date=today + timedelta(days=12),
                start_time=time(9, 30),
                end_time=time(12, 0),
                location="Main Auditorium & Campus",
                is_featured=True,
            )
            Event.objects.create(
                title="Regional STEM & Robotics Expo",
                category="academic",
                summary="Student teams present engineering prototypes and coding challenges.",
                description=(
                    "Join us in the Innovation Hall to see student robotics, AI projects, "
                    "and renewable energy models."
                ),
                event_date=today + timedelta(days=24),
                start_time=time(10, 0),
                end_time=time(15, 0),
                location="Innovation Hall",
                is_featured=True,
            )
            Event.objects.create(
                title="Varsity Athletics Invitational",
                category="sports",
                summary="Track, soccer, and basketball matches featuring visiting partner schools.",
                description="All families and alumni are welcome to support our student athletes.",
                event_date=today + timedelta(days=35),
                start_time=time(13, 0),
                end_time=time(17, 30),
                location="School Athletics Complex",
            )

        # Announcements
        if not Announcement.objects.exists():
            Announcement.objects.create(
                title="2026-2027 Priority Admissions Deadline Approaching",
                priority="important",
                category="Admissions",
                summary="Submit online applications by March 31 for priority placement and scholarship review.",
                body=(
                    "Families applying for Kindergarten through Grade 12 for the 2026-2027 academic "
                    "year are encouraged to submit their online application before the priority deadline."
                ),
                is_pinned=True,
            )
            Announcement.objects.create(
                title="Winter Term Report Cards Available",
                priority="general",
                category="Academics",
                summary="Parent-teacher conference sign-ups open this Friday at 8:00 AM.",
                body=(
                    "Winter term progress reports have been published. Please review your student's "
                    "feedback and book a 15-minute conference slot with their advisor."
                ),
            )
            Announcement.objects.create(
                title="Updated Morning Drop-Off Traffic Pattern",
                priority="urgent",
                category="Campus Operations",
                summary="East Gate lane opens at 7:15 AM to ease morning arrival congestion.",
                body=(
                    "Effective Monday, all elementary carpool vehicles should enter via the East Gate "
                    "between 7:15 AM and 8:05 AM. Middle and High School drop-off remains at the North Loop."
                ),
            )

        # Admissions Steps, Requirements, Fees, FAQs
        if not AdmissionStep.objects.exists():
            for num, title, desc in [
                (1, "Submit Inquiry / Application", "Complete our online application form in under 10 minutes."),
                (2, "Campus Tour & Assessment", "Visit our campus and complete a grade-appropriate readiness check."),
                (3, "Family Conversation", "Meet with our Admissions Director and division leadership."),
                (4, "Offer & Enrollment", "Receive your admission decision and finalize course registration."),
            ]:
                AdmissionStep.objects.create(
                    step_number=num, title=title, description=desc, order=num
                )

        if not AdmissionRequirement.objects.exists():
            AdmissionRequirement.objects.create(
                grade_level="Kindergarten - Grade 5",
                title="Early & Elementary Requirements",
                details="Completed online application form\nCopy of birth certificate\nImmunization & health record\nPrevious school report (Grades 1-5)",
                order=1,
            )
            AdmissionRequirement.objects.create(
                grade_level="Grades 6 - 12",
                title="Middle & High School Requirements",
                details="Completed online application form\nOfficial transcripts from past 2 years\nOne teacher recommendation\nAdmissions readiness assessment",
                order=2,
            )

        if not TuitionFee.objects.exists():
            TuitionFee.objects.create(
                grade_level="Kindergarten",
                tuition_amount="$11,500",
                registration_fee="$250",
                billing_cycle="Per Academic Year",
                notes="Includes learning supplies & field trips",
                order=1,
            )
            TuitionFee.objects.create(
                grade_level="Elementary (Grades 1-5)",
                tuition_amount="$12,800",
                registration_fee="$250",
                billing_cycle="Per Academic Year",
                notes="10% sibling discount available",
                order=2,
            )
            TuitionFee.objects.create(
                grade_level="Middle School (Grades 6-8)",
                tuition_amount="$14,200",
                registration_fee="$300",
                billing_cycle="Per Academic Year",
                notes="Includes STEM lab & Chromebook program",
                order=3,
            )
            TuitionFee.objects.create(
                grade_level="High School (Grades 9-12)",
                tuition_amount="$15,900",
                registration_fee="$350",
                billing_cycle="Per Academic Year",
                notes="Includes AP exam prep & college counseling",
                order=4,
            )

        if not AdmissionFAQ.objects.exists():
            AdmissionFAQ.objects.create(
                question="Do you offer financial aid or scholarships?",
                answer="Yes. Need-based financial aid and merit scholarships are available for qualifying families.",
                order=1,
            )
            AdmissionFAQ.objects.create(
                question="What is the average class size?",
                answer="Our average class size is 16 students, maintaining a 10:1 student-to-teacher ratio.",
                order=2,
            )
            AdmissionFAQ.objects.create(
                question="Can we schedule a private campus tour before applying?",
                answer="Absolutely! Use our Contact Us page to request a personalized campus visit.",
                order=3,
            )

        if not CampusFacility.objects.exists():
            CampusFacility.objects.create(
                title="STEM & Robotics Innovation Lab",
                category="Academics",
                description="Equipped with 3D printers, electronics workbenches, and coding stations.",
                icon_name="robot",
                order=1,
            )
            CampusFacility.objects.create(
                title="Central Library & Media Hub",
                category="Learning",
                description="Over 18,000 print and digital volumes with quiet study and group pods.",
                icon_name="book-open",
                order=2,
            )
            CampusFacility.objects.create(
                title="Performing Arts Auditorium",
                category="Arts",
                description="A 450-seat theater with acoustic staging for music, drama, and assemblies.",
                icon_name="masks-theater",
                order=3,
            )
            CampusFacility.objects.create(
                title="Athletics & Track Complex",
                category="Sports",
                description="Regulation soccer pitch, multi-court gymnasium, and 400m all-weather track.",
                icon_name="futbol",
                order=4,
            )

        if not Achievement.objects.exists():
            Achievement.objects.create(
                title="National STEM Excellence School",
                year="2026",
                issuing_body="National Education Council",
                description="Recognized for top-tier student innovation in science and engineering.",
                order=1,
            )
            Achievement.objects.create(
                title="Regional Robotics Champions",
                year="2025",
                issuing_body="First Tech Robotics League",
                description="Our Varsity Robotics Team placed 1st across 42 competing regional schools.",
                order=2,
            )
            Achievement.objects.create(
                title="Green Campus Gold Certification",
                year="2025",
                issuing_body="Eco-Schools Alliance",
                description="Awarded for solar integration, campus recycling, and student sustainability projects.",
                order=3,
            )

        for grade_key, sms_lvl in [
            ("kindergarten", 1),
            ("grade_1_5", 2),
            ("grade_6_8", 3),
            ("grade_9_12", 4),
        ]:
            GradeMapping.objects.get_or_create(
                applying_grade=grade_key, defaults={"sms_level": sms_lvl}
            )

        if not ClubActivity.objects.exists():
            ClubActivity.objects.create(
                name="Robotics & Coding Guild",
                category="stem",
                schedule="Tuesdays & Thursdays, 3:15 PM",
                description="Design autonomous robots, learn Python, and compete in regional STEM challenges.",
                icon_name="robot",
                order=1,
            )
            ClubActivity.objects.create(
                name="Choir & Performing Arts",
                category="arts",
                schedule="Wednesdays, 3:15 PM",
                description="Vocal harmony, stagecraft, and annual musical theater productions.",
                icon_name="music",
                order=2,
            )
            ClubActivity.objects.create(
                name="Varsity Soccer & Track",
                category="sports",
                schedule="Mon / Wed / Fri, 3:30 PM",
                description="Competitive athletics focused on teamwork, fitness, and sportsmanship.",
                icon_name="futbol",
                order=3,
            )
            ClubActivity.objects.create(
                name="Debate & Model UN",
                category="leadership",
                schedule="Fridays, 3:15 PM",
                description="Public speaking, policy research, and diplomacy across inter-school conferences.",
                icon_name="comments",
                order=4,
            )

        if not DailyScheduleItem.objects.exists():
            for idx, (t_range, act, div, desc) in enumerate(
                [
                    ("7:45 AM - 8:15 AM", "Morning Arrival & Advisory", "All Grades", "Community check-in, reading, and daily announcements."),
                    ("8:15 AM - 12:00 PM", "Core Academic Blocks", "All Grades", "Mathematics, English, Sciences, and Humanities."),
                    ("12:00 PM - 12:50 PM", "Lunch & Outdoor Recess", "All Grades", "Nutritious dining and supervised courtyard play."),
                    ("12:50 PM - 3:00 PM", "Labs, Arts & Electives", "All Grades", "STEM labs, visual arts, world languages, and PE."),
                    ("3:10 PM - 4:30 PM", "Clubs & Athletics", "Optional", "Co-curricular enrichment, robotics, sports, and study hall."),
                ],
                start=1,
            ):
                DailyScheduleItem.objects.create(
                    time_range=t_range,
                    activity=act,
                    division=div,
                    description=desc,
                    order=idx,
                )

        if not PartnerLogo.objects.exists():
            for idx, (p_name, p_cat) in enumerate(
                [
                    ("National STEM Alliance", "STEM Partner"),
                    ("Global Schools Accreditation", "Accreditation"),
                    ("First Tech Robotics League", "Competition"),
                    ("Community Arts Council", "Arts Partner"),
                ],
                start=1,
            ):
                PartnerLogo.objects.create(name=p_name, category=p_cat, order=idx)

        self.stdout.write(self.style.SUCCESS("Successfully seeded dynamic school data."))
