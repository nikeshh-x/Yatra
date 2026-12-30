from django.contrib.auth import get_user_model
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import RegisterSerializer, UserSerializer

User = get_user_model()


def get_token_for_user(user):
    refresh = RefreshToken.for_user(user)
    return {
        "refresh": str(refresh),
        "access": str(refresh.access_token),
    }


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]

    def create(self, request, *args, **kwargs):
        from django.db import transaction
        from apps.notifications.services import send_notification
        from apps.notifications.models import NotificationType

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        with transaction.atomic():
            user = serializer.save()
            send_notification(
                user=user,
                type=NotificationType.WELCOME,
                title="Welcome to Yatra!",
                body=(
                    f"Hi {user.first_name}, welcome to Yatra!"
                    f"Start exploring treks, tours, hotels, and homestays across Nepal."
                    f"Your journey begins now."
                ),
                data={"url": "/", "role": user.role},
            )

        tokens = get_token_for_user(user)
        user_data = UserSerializer(user).data
        return Response(
            {"user": user_data, "tokens": tokens}, status=status.HTTP_201_CREATED
        )


class MeView(generics.RetrieveUpdateAPIView):
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user
