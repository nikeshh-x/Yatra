from django.urls import path
from apps.chatbot.api.views import ChatHistoryView, ChatResultView, ChatSendView

app_name = "chatbot"

urlpatterns = [
    path("", ChatSendView.as_view(), name="chat-send"),
    path("result/<str:task_id>/", ChatResultView.as_view(), name="chat-result"),
    path("history/", ChatHistoryView.as_view(), name="chat-history"),
]
