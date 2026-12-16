from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from .models import AdmissionApplication, ContactMessage


class StyledFormMixin:
    """Applies Bootstrap form classes to all form widgets."""

    def apply_widget_classes(self):
        for name, field in self.fields.items():
            if name == "website":
                continue
            existing = field.widget.attrs.get("class", "")
            if isinstance(field.widget, forms.Select):
                field.widget.attrs["class"] = f"{existing} form-select".strip()
            else:
                field.widget.attrs["class"] = f"{existing} form-control".strip()
                if isinstance(field.widget, forms.Textarea):
                    field.widget.attrs.setdefault("rows", 4)


class HoneypotMixin(forms.Form):
    """Adds an invisible honeypot field to block automated spam bots."""

    website = forms.CharField(
        required=False,
        label="",
        widget=forms.TextInput(
            attrs={
                "class": "d-none",
                "tabindex": "-1",
                "autocomplete": "off",
                "aria-hidden": "true",
            }
        ),
    )

    def clean_website(self):
        if self.cleaned_data.get("website"):
            raise ValidationError("Spam submission detected.")
        return ""


class ContactForm(HoneypotMixin, StyledFormMixin, forms.ModelForm):
    """Public contact us inquiry form."""

    class Meta:
        model = ContactMessage
        fields = ["name", "email", "phone", "subject", "message"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Your full name"}),
            "email": forms.EmailInput(attrs={"placeholder": "you@example.com"}),
            "phone": forms.TextInput(attrs={"placeholder": "+1 (555) 000-0000"}),
            "subject": forms.TextInput(attrs={"placeholder": "How can we help?"}),
            "message": forms.Textarea(
                attrs={"placeholder": "Write your message or question here..."}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_widget_classes()


class AdmissionApplicationForm(HoneypotMixin, StyledFormMixin, forms.ModelForm):
    """Public online student admission application form with optional documents."""

    MAX_FILE_SIZE_MB = 5

    class Meta:
        model = AdmissionApplication
        fields = [
            "student_first_name",
            "student_last_name",
            "date_of_birth",
            "gender",
            "applying_grade",
            "previous_school",
            "parent_name",
            "parent_email",
            "parent_phone",
            "address",
            "birth_certificate",
            "academic_transcript",
            "immunization_record",
            "notes",
        ]
        widgets = {
            "student_first_name": forms.TextInput(attrs={"placeholder": "First name"}),
            "student_last_name": forms.TextInput(attrs={"placeholder": "Last name"}),
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
            "previous_school": forms.TextInput(
                attrs={"placeholder": "Current or previous school (if applicable)"}
            ),
            "parent_name": forms.TextInput(
                attrs={"placeholder": "Parent or legal guardian full name"}
            ),
            "parent_email": forms.EmailInput(attrs={"placeholder": "parent@example.com"}),
            "parent_phone": forms.TextInput(attrs={"placeholder": "+1 (555) 000-0000"}),
            "address": forms.Textarea(
                attrs={"placeholder": "Full residential address", "rows": 3}
            ),
            "notes": forms.Textarea(
                attrs={
                    "placeholder": "Any medical notes, interests, or questions (optional)",
                    "rows": 3,
                }
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_widget_classes()

    def _validate_file_size(self, field_name):
        uploaded = self.cleaned_data.get(field_name)
        if uploaded and uploaded.size > self.MAX_FILE_SIZE_MB * 1024 * 1024:
            raise ValidationError(
                f"File size must be under {self.MAX_FILE_SIZE_MB} MB."
            )
        return uploaded

    def clean_date_of_birth(self):
        date_of_birth = self.cleaned_data["date_of_birth"]
        today = timezone.localdate()
        if date_of_birth > today:
            raise ValidationError("Date of birth cannot be in the future.")
        age = (
            today.year
            - date_of_birth.year
            - ((today.month, today.day) < (date_of_birth.month, date_of_birth.day))
        )
        if age < 2 or age > 25:
            raise ValidationError(
                "Please enter a valid date of birth for a school applicant."
            )
        return date_of_birth

    def clean_birth_certificate(self):
        return self._validate_file_size("birth_certificate")

    def clean_academic_transcript(self):
        return self._validate_file_size("academic_transcript")

    def clean_immunization_record(self):
        return self._validate_file_size("immunization_record")


class ApplicationStatusForm(StyledFormMixin, forms.Form):
    """Lookup form for checking an admission application status."""

    reference_code = forms.CharField(
        max_length=32,
        widget=forms.TextInput(attrs={"placeholder": "e.g. BB-2026-0001"}),
    )
    parent_email = forms.EmailField(
        widget=forms.EmailInput(attrs={"placeholder": "parent@example.com"}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.apply_widget_classes()
