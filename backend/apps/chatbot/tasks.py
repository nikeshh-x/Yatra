import logging

from celery import shared_task
from django.utils import timezone

from .models import ChatMessage, ChatStatus
from .services import OpenAIError, generate_response

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    autoretry_for=(OpenAIError,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 2},
)
def generate_chat_response(self, chat_message_id):
    chat = ChatMessage.objects.get(pk=chat_message_id)

    if chat.status == ChatStatus.SUCCESS:
        logger.info(
            "Chat %s already processed, skipping (task %s)",
            chat.id, self.request.id,
        )
        return {"status": "already_done"}
    chat.status = ChatStatus.PROCESSING
    chat.save(update_fields=["status"])

    logger.info(
        "Processing chat %s (attempt %d, task %s)",
        chat.id, self.request.retries + 1, self.request.id,
    )

    try:
        response = generate_response(chat.message)
    except OpenAIError as exc:
        logger.warning(
            "OpenAI failed for chat %s (attempt %d): %s",
            chat.id, self.request.retries + 1, exc.message,
        )
        # If we're on the last attempt (or max_retries exhausted),
        # mark chat FAILED with the error.
        if self.request.retries >= self.max_retries:
            chat.status = ChatStatus.FAILED
            chat.error = exc.message
            chat.completed_at = timezone.now()
            chat.save(update_fields=["status", "error", "completed_at"])
            logger.error(
                "Chat %s permanently failed after %d retries: %s",
                chat.id, self.request.retries + 1, exc.message,
            )
        # Re-raise so autoretry kicks in (or Celery records the failure)
        raise

    # Success — write the answer back
    chat.response = response
    chat.status = ChatStatus.SUCCESS
    chat.completed_at = timezone.now()
    chat.save(update_fields=["response", "status", "completed_at"])

    logger.info(
        "Chat %s completed (%d chars, took %s)",
        chat.id, len(response),
        chat.completed_at - chat.created_at,
    )

    return {"status": "success", "chat_id": str(chat.id)}