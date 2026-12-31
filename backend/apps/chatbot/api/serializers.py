from rest_framework import serializers

from apps.chatbot.models import ChatMessage


class ChatRequestSerializer(serializers.Serializer):
    message = serializers.CharField(
        required=True,
        allow_blank=False,
        help_text="Your tourism-related question for the AI assistant.",
    )

    def validate_message(self, value):
        value = value.strip()
        if len(value) < 3:
            raise serializers.ValidationError("Message must be at least 3 characters.")
        if len(value) > 2000:
            raise serializers.ValidationError(
                "Message must be 2000 characters or fewer."
            )
        return value


class ChatResultSerializer(serializers.ModelSerializer):
    chat_id = serializers.UUIDField(source="id", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = ChatMessage
        fields = (
            "task_id",
            "chat_id",
            "status",
            "status_display",
            "message",
            "response",
            "error",
            "created_at",
            "completed_at",
        )
        read_only_fields = fields


class ChatMessageSerializer(serializers.ModelSerializer):

    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = ChatMessage
        fields = (
            "id",
            "task_id",
            "message",
            "response",
            "status",
            "status_display",
            "error",
            "created_at",
            "completed_at",
        )
        read_only_fields = fields


class ChatMessageListSerializer(serializers.ModelSerializer):
    message_preview = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = ChatMessage
        fields = (
            "id",
            "task_id",
            "message_preview",
            "status",
            "status_display",
            "created_at",
            "completed_at",
        )
        read_only_fields = fields

    def get_message_preview(self, obj):
        text = obj.message.strip()
        if len(text) > 80:
            return text[:80] + "…"
        return text
