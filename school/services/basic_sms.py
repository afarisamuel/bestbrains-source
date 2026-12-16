import json
import urllib.error
import urllib.request

from django.conf import settings
from django.utils import timezone

from school.models import AdmissionPageContent, GradeMapping


def _map_gender(gender_value):
    mapping = {
        "female": "Female",
        "male": "Male",
        "other": "Other",
    }
    return mapping.get(gender_value, "Other")


def sync_application_to_basic_sms(application, confirm_different_child=False):
    """Pushes an accepted AdmissionApplication to basic-sms POST /api/students.

    Returns (success: bool, message: str).
    """
    base_url = getattr(settings, "BASIC_SMS_URL", "").rstrip("/")
    api_key = getattr(settings, "BASIC_SMS_MASTER_API_KEY", "").strip()
    tenant_sub = getattr(settings, "BASIC_SMS_TENANT_SUBDOMAIN", "").strip()

    if not base_url or not api_key:
        return False, "BASIC_SMS_URL or BASIC_SMS_MASTER_API_KEY is not configured."

    if application.sms_student_id:
        return True, f"Already synced (Enrollment: {application.sms_enrollment_num or application.sms_student_id})."

    admission_cfg = AdmissionPageContent.load()
    mapping = GradeMapping.objects.filter(
        applying_grade=application.applying_grade
    ).first()

    payload = {
        "first_name": application.student_first_name,
        "last_name": application.student_last_name,
        "gender": _map_gender(application.gender),
        "dob": application.date_of_birth.isoformat(),
        "address": application.address,
        "previous_school": application.previous_school or None,
        "guardian_name": application.parent_name,
        "guardian_email": application.parent_email,
        "guardian_phone": application.parent_phone,
        "academic_year": admission_cfg.academic_year,
        "status": "ACTIVE",
        "admission_date": timezone.now().strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    if mapping:
        payload["level"] = mapping.sms_level
        if mapping.sms_class_id:
            payload["class_id"] = mapping.sms_class_id

    url = f"{base_url}/api/students"
    if confirm_different_child:
        url += "?confirm_different_child=true"

    headers = {
        "Content-Type": "application/json",
        "X-Master-API-Key": api_key,
        "X-Integration-Source": "bestbrains-web",
    }
    if tenant_sub:
        headers["X-Tenant-Subdomain"] = tenant_sub

    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read().decode("utf-8"))
            application.sms_student_id = str(body.get("id", ""))
            application.sms_enrollment_num = str(body.get("enrollment_num", ""))
            application.sms_synced_at = timezone.now()
            application.sms_sync_error = ""
            application.save(
                update_fields=[
                    "sms_student_id",
                    "sms_enrollment_num",
                    "sms_synced_at",
                    "sms_sync_error",
                ]
            )
            return True, (
                f"Enrolled in basic-sms (Enrollment #{application.sms_enrollment_num or application.sms_student_id})."
            )
    except urllib.error.HTTPError as exc:
        err_body = exc.read().decode("utf-8", errors="replace")
        application.sms_sync_error = f"HTTP {exc.code}: {err_body}"
        application.save(update_fields=["sms_sync_error"])
        return False, application.sms_sync_error
    except Exception as exc:
        application.sms_sync_error = str(exc)
        application.save(update_fields=["sms_sync_error"])
        return False, application.sms_sync_error
