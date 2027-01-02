from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.chatbot.models import ChatMessage, ChatStatus
from apps.chatbot.tasks import generate_chat_response
from .serializers import (
    ChatMessageListSerializer,
    ChatRequestSerializer,
    ChatResultSerializer,
)


class ChatSendView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        payload = ChatRequestSerializer(data=request.data)
        payload.is_valid(raise_exception=True)

        chat = ChatMessage.objects.create(
            user=request.user,
            message=payload.validated_data["message"],
        )
        task = generate_chat_response.delay(str(chat.id))

        chat.task_id = task.id
        chat.save(update_fields=["task_id"])

        return Response(
            {
                "task_id": task.id,
                "chat_id": str(chat.id),
                "status": chat.status,
            },
            status=status.HTTP_202_ACCEPTED,
        )


class ChatResultView(generics.RetrieveAPIView):
    serializer_class = ChatResultSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "task_id"

    def get_queryset(self):
        return ChatMessage.objects.filter(user=self.request.user)


class ChatHistoryView(generics.ListAPIView):
    serializer_class = ChatMessageListSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return ChatMessage.objects.filter(user=self.request.user).order_by(
            "-created_at"
        )
