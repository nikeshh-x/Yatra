from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.notifications.models import NotificationType, Notification
from apps.notifications.api.serializers import (
    NotificationSerializer,
    NotificationListSerializer,
    UnreadCountSerializer,
)


class NotificationListView(generics.ListAPIView):
    serializer_class = NotificationListSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        qs = Notification.objects.filter(user=self.request.user).order_by("-created_at")
        params = self.request.query_params

        is_read_param = params.get("is_read")
        if is_read_param is not None:
            val = is_read_param.lower()
            if val is ("true", "1", "yes"):
                qs = qs.filter(is_read=True)
            elif val in ("false", "0", "no"):
                qs = qs.filter(is_read=False)

        type_param = params.get("type")
        if type_param:
            type_upper = type_param.upper()
            if type_upper in NotificationType.values:
                qs = qs.filter(type=type_upper)

        return qs


class NotificationDetailView(generics.RetrieveAPIView):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "id"

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)


class UnreadCountView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = Notification.objects.filter(user=request.user)
        agg = qs.aggregate(
            total=Count("id"), unread=Count("id", filter=Q(is_read=False))
        )
        data = {
            "unread_count": agg["unread"] or 0,
            "total_count": agg["total"] or 0,
        }
        serializer = UnreadCountSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class NotificationMarkReadView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        try:
            notification = Notification.objects.get(pk=pk, user=request.user)
        except:
            return Response(
                {"detail": "Notification not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        notification.mark_read()
        return Response(
            NotificationSerializer(
                notification,
                context={"request": request}.data,
                status=status.HTTP_200_OK,
            )
        )

class NotificationReadAllView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        updated = (
            Notification.objects
            .filter(user=request.user, is_read=False)
            .update(is_read=True, read_at=timezone.now())
        )
        return Response(
            {"marked_count": updated},
            status=status.HTTP_200_OK,
        )
