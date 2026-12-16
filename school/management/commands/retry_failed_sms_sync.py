from django.core.management.base import BaseCommand

from school.models import AdmissionApplication
from school.services.basic_sms import sync_application_to_basic_sms


class Command(BaseCommand):
    help = "Retries syncing accepted AdmissionApplications that have not yet been enrolled in basic-sms."

    def handle(self, *args, **options):
        pending = AdmissionApplication.objects.filter(
            status="accepted", sms_student_id=""
        )
        total = pending.count()
        if total == 0:
            self.stdout.write("No pending accepted applications to sync.")
            return

        succeeded = 0
        failed = 0
        for app in pending:
            ok, msg = sync_application_to_basic_sms(app)
            if ok:
                succeeded += 1
                self.stdout.write(self.style.SUCCESS(f"{app.reference_code}: {msg}"))
            else:
                failed += 1
                self.stdout.write(self.style.WARNING(f"{app.reference_code}: {msg}"))

        self.stdout.write(
            f"Completed retry: {succeeded} succeeded, {failed} failed (out of {total})."
        )
