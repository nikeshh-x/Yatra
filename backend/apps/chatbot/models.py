import uuid
from django.db import models
from django.conf import settings


class ChatStatus(models.TextChoices):
    PENDING = "PENDING", "Pending"
    PROCESSING = "PROCESSING", "Processing"
    SUCCESSS = "SUCCESSS", "Success"
    FAILED = "FAILED", "Failed"


class ChatMessage(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="chat_messages"
    )
    message = models.TextField()
    response = models.TextField(blank=True, default="")
    task_id = models.CharField(
        max_length=100,
        blank=True,
        default="",
        db_index=True,
        help_text="Celery task UUID — frontend polls /result/{task_id}/.",
    )
    status = models.CharField(
        max_length=15,
        choices=ChatStatus.choices,
        default=ChatStatus.PENDING,
        db_index=True,
    )
    error = models.TextField(
        blank=True,
        default="",
        help_text="Set when status=FAILED (OpenAI error, timeout etc.).",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "chat_messages"
        ordering = ["-created_at"]
        verbose_name = "Chat Messages"
        verbose_name_plural = "Chat Messages"
        indexes = [
            models.Index(fields=["user", "-created_at"]),
        ]

    def __str__(self):
        preview = self.message[:40] + ("..." if len(self.message) > 40 else "")
        return f"[{self.status}] {self.user.email} : {preview}"

    @property
    def is_success(self):
        return self.status == ChatStatus.SUCCESSS

    @property
    def is_failed(self):
        return self.status == ChatStatus.FAILED

    @property
    def is_processing(self):
        return self.status in (ChatStatus.PENDING, ChatStatus.PROCESSING)
    
