from rest_framework import generics, permissions, status
from rest_framework.response import Response
from common.permissions import IsVendor
from apps.vendors.models import VendorProfile
from .serializers import (
    VendorProfileCreateSerializer,
    VendorProfileSerializer,
    VendorProfileUpdateSerializer,
)


class VendorMe(generics.GenericAPIView):
    permission_classes = [permissions.IsAuthenticated, IsVendor]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return VendorProfileCreateSerializer
        if self.request.method in ("PUT", "PATCH"):
            return VendorProfileUpdateSerializer
        return VendorProfileSerializer

    def _get_profile_or_none(self):
        return VendorProfile.objects.filter(user=self.request.user).first()

    def get(self, request, *args, **kwargs):
        profile = self._get_profile_or_none()
        if not profile:
            return Response(
                {"detail": "No vendor profile exists for this account."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = VendorProfileSerializer(profile, context={"request": request})
        return Response(serializer.data)

    def post(self, request, *args, **kwargs):
        if self._get_profile_or_none():
            return Response(
                {"detail": "Vendor Profile already exists."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = VendorProfileCreateSerializer(
            data=request.data, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        profile = serializer.save()
        return Response(
            VendorProfileSerializer(profile, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    def patch(self, request, *args, **kwargs):
        profile = self._get_profile_or_none()
        if not profile:
            return Response(
                {"detail": "No vendot profile exists for this account."},
                status=status.HTTP_404_NOT_FOUND,
            )
        serializer = VendorProfileUpdateSerializer(
            profile,
            data=request.data,
            partial=True,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            VendorProfileSerializer(profile, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )
