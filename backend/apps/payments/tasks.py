import logging
from datetime import timedelta
from celery import shared_task
from django.utils import timezone

from apps.payments.models import Payment, PaymentStatus

logger = logging.getLogger(__name__)

RECONCILE_MIN_AGE_MINUTES = 5
RECONCILE_BATCH_SIZE = 100


@shared_task(bind=True)
def reconcile_payments_task(self):
    """
    Reconcile PENDING/PROCESSING payments against Khalti.

    For each eligible payment, calls Khalti's lookup endpoint and
    applies the result through the same code path the webhook uses
    (`_apply_lookup_result`). Idempotent.
    """
    from .services import khalti
    from .api.views import _apply_lookup_result

    cutoff = timezone.now() - timedelta(minutes=RECONCILE_MIN_AGE_MINUTES)

    queryset = (
        Payment.objects
        .filter(
            provider="KHALTI",
            status__in=[PaymentStatus.PENDING, PaymentStatus.PROCESSING],
            created_at__lt=cutoff,
        )
        .exclude(transaction_id="")     # nothing to look up without pidx
        .order_by("created_at")
        [:RECONCILE_BATCH_SIZE]
    )

    checked = 0
    success = 0
    failed = 0
    cancelled = 0
    unchanged = 0
    errors = 0

    for payment in queryset:
        checked += 1
        try:
            khalti_data = khalti.lookup_payment(payment.transaction_id)
        except khalti.KhaltiError as exc:
            logger.warning(
                "Reconcile: Khalti lookup failed for payment %s: %s",
                payment.payment_number, exc.message,
            )
            errors += 1
            continue

        payment = _apply_lookup_result(payment, khalti_data)

        if payment.status == PaymentStatus.SUCCESS:
            success += 1
            logger.info(
                "Reconcile: payment %s → SUCCESS (booking %s confirmed)",
                payment.payment_number, payment.booking.booking_number,
            )
        elif payment.status == PaymentStatus.FAILED:
            failed += 1
            logger.info(
                "Reconcile: payment %s → FAILED",
                payment.payment_number,
            )
        elif payment.status == PaymentStatus.CANCELLED:
            cancelled += 1
            logger.info(
                "Reconcile: payment %s → CANCELLED",
                payment.payment_number,
            )
        else:
            unchanged += 1

    summary = {
        "checked": checked,
        "success": success,
        "failed": failed,
        "cancelled": cancelled,
        "unchanged": unchanged,
        "errors": errors,
    }

    logger.info("Reconcile payments task finished: %s", summary)
    return summary