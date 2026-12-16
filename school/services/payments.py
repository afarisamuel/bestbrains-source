"""Payment provider helpers for the optional application fee.

Providers use hosted checkout so card data never touches this application.
Both adapters talk plain HTTP through ``urllib`` to keep dependencies small.
"""

import json
import logging
import urllib.error
import urllib.parse
import urllib.request
import uuid
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.utils import timezone

from ..models import ApplicationPayment

logger = logging.getLogger("school.payments")


def application_fee():
    """Return the configured fee as a Decimal, or ``None`` when disabled."""
    raw = getattr(settings, "APPLICATION_FEE_AMOUNT", "0")
    try:
        amount = Decimal(str(raw))
    except (InvalidOperation, TypeError):
        return None
    if amount <= 0:
        return None
    return amount.quantize(Decimal("0.01"))


def payments_enabled():
    provider = getattr(settings, "PAYMENT_PROVIDER", "")
    if application_fee() is None:
        return False
    if provider == "paystack":
        return bool(getattr(settings, "PAYSTACK_SECRET_KEY", ""))
    if provider == "stripe":
        return bool(getattr(settings, "STRIPE_SECRET_KEY", ""))
    return False


def _post_json(url, payload, headers):
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    timeout = int(getattr(settings, "PAYMENTS_TIMEOUT", "15"))
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _get_json(url, headers):
    request = urllib.request.Request(url, headers=headers, method="GET")
    timeout = int(getattr(settings, "PAYMENTS_TIMEOUT", "15"))
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _new_reference(application):
    return f"{application.reference_code}-{uuid.uuid4().hex[:10]}"


def start_payment(application, callback_url):
    """Create (or reuse) a pending payment and return its checkout URL."""
    provider = getattr(settings, "PAYMENT_PROVIDER", "")
    fee = application_fee()
    if fee is None or provider not in ("paystack", "stripe"):
        raise RuntimeError("Payments are not configured.")

    payment, _ = ApplicationPayment.objects.get_or_create(
        application=application,
        defaults={
            "provider": provider,
            "reference": _new_reference(application),
            "amount": fee,
            "currency": getattr(settings, "APPLICATION_FEE_CURRENCY", "USD"),
        },
    )

    if payment.status == "paid":
        return payment
    if payment.checkout_url and payment.status == "pending":
        return payment

    if provider == "paystack":
        _initialize_paystack(payment, application, callback_url)
    else:
        _initialize_stripe(payment, application, callback_url)
    return payment


def _initialize_paystack(payment, application, callback_url):
    # Paystack expects the smallest currency unit (kobo, pesewas, cents).
    amount_minor = int(payment.amount * 100)
    body = _post_json(
        "https://api.paystack.co/transaction/initialize",
        {
            "email": application.parent_email,
            "amount": amount_minor,
            "currency": payment.currency,
            "reference": payment.reference,
            "callback_url": callback_url,
            "metadata": {
                "application": application.reference_code,
                "student": (
                    f"{application.student_first_name} "
                    f"{application.student_last_name}"
                ),
            },
        },
        {"Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}"},
    )
    if not body.get("status"):
        raise RuntimeError(body.get("message", "Paystack rejected the request."))
    data = body.get("data", {})
    payment.provider_reference = data.get("reference", "")
    payment.checkout_url = data.get("authorization_url", "")
    payment.raw_response = body
    payment.save(update_fields=["provider_reference", "checkout_url", "raw_response"])


def _initialize_stripe(payment, application, callback_url):
    amount_minor = int(payment.amount * 100)
    form = urllib.parse.urlencode(
        {
            "mode": "payment",
            "success_url": callback_url + "?session_id={CHECKOUT_SESSION_ID}",
            "cancel_url": callback_url + "?cancelled=1",
            "customer_email": application.parent_email,
            "client_reference_id": payment.reference,
            "line_items[0][quantity]": 1,
            "line_items[0][price_data][currency]": payment.currency.lower(),
            "line_items[0][price_data][unit_amount]": amount_minor,
            "line_items[0][price_data][product_data][name]": (
                f"Application fee - {application.reference_code}"
            ),
        },
        safe="{}",
    )
    request = urllib.request.Request(
        "https://api.stripe.com/v1/checkout/sessions",
        data=form.encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.STRIPE_SECRET_KEY}",
            "Content-Type": "application/x-www-form-urlencoded",
        },
        method="POST",
    )
    timeout = int(getattr(settings, "PAYMENTS_TIMEOUT", "15"))
    with urllib.request.urlopen(request, timeout=timeout) as response:
        body = json.loads(response.read().decode("utf-8"))
    payment.provider_reference = body.get("id", "")
    payment.checkout_url = body.get("url", "")
    payment.raw_response = body
    payment.save(update_fields=["provider_reference", "checkout_url", "raw_response"])


def verify_payment(payment):
    """Confirm a payment with the provider and update local state."""
    if payment.status == "paid":
        return True
    if payment.provider == "paystack":
        return _verify_paystack(payment)
    return _verify_stripe(payment)


def _verify_paystack(payment):
    try:
        body = _get_json(
            f"https://api.paystack.co/transaction/verify/{payment.reference}",
            {"Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}"},
        )
    except Exception:
        logger.exception("Paystack verification failed for %s", payment.reference)
        return False
    data = body.get("data", {})
    if data.get("status") == "success":
        payment.mark_paid(
            provider_reference=data.get("reference", ""), raw_response=body
        )
        return True
    payment.status = "failed"
    payment.raw_response = body
    payment.save(update_fields=["status", "raw_response"])
    return False


def _verify_stripe(payment):
    try:
        body = _get_json(
            f"https://api.stripe.com/v1/checkout/sessions/{payment.provider_reference}",
            {"Authorization": f"Bearer {settings.STRIPE_SECRET_KEY}"},
        )
    except Exception:
        logger.exception("Stripe verification failed for %s", payment.reference)
        return False
    if body.get("payment_status") == "paid":
        payment.mark_paid(
            provider_reference=body.get("id", ""), raw_response=body
        )
        return True
    return False


def mark_payment_paid(payment, provider_reference=""):
    """Used by provider callbacks that already carry a signature check."""
    payment.mark_paid(provider_reference=provider_reference)
    payment.paid_at = payment.paid_at or timezone.now()
    payment.save(update_fields=["paid_at"])
