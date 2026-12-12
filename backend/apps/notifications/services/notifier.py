import logging
from django.conf import settings
from django.core.mail import send_mail
from apps.notifications.models import Notification

logger = logging.getLogger(__name__)


def send_notification(
    user,
    type,
    title,
    body="",
    data=None,
    send_email=True,
    email_subject=None,
):
    if user is None:
        logger.warning("send_notification: user is None, skipping")
        return None

    if not getattr(user, "is_active", False):
        logger.warning(
            "send_notification: user %s is inactive, skipping",
            getattr(user, "email", user.pk),
        )
        return None

    data = data or {}

    notification = Notification.objects.create(
        user=user,
        type=type,
        title=title,
        body=body or "",
        data=data,
    )
    logger.info(
        "Notification craeted: id=%s user=%s type=%s",
        notification.id,
        user.email,
        type,
    )

    if send_mail and user.email:
        _send_email(user=user, subject=email_subject or title, body=body or title)
        return notification


def _send_email(user, subject, body):
    from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "Yatra <noreply@yatra.local>")
    try:
        send_mail(
            subject=subject,
            message=body,
            from_email=from_email,
            recipent_list=[user.email],
            fail_silently=False,
        )
        logger.info(
            "Email sent to=%s subject=%r",
            user.email,
            subject,
        )
    except Exception as exc:
        logger.warning(
            "Email send failed: to=%s subject=%r error=%s", user.email, subject, exc
        )
