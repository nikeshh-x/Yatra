from rest_framework import generics, permissions, status
from rest_framework.response import Response
from common.permissions import IsVendor
from apps.vendors.models import VendorProfile, VerificationDocument, VerificationStatus
from .serializers import (
    VendorProfileCreateSerializer,
    VendorProfileSerializer,
    VendorProfileUpdateSerializer,
    VerificationDocumentSerializer,
)

from rest_framework.parsers import FormParser, MultiPartParser


class VendorMeView(generics.GenericAPIView):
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


class VendorDocumentListCreateView(generics.ListCreateAPIView):
    serializer_class = VerificationDocumentSerializer
    permission_classes = [permissions.IsAuthenticated, IsVendor]
    parser_classes = [MultiPartParser, FormParser]

    def _get_profile_or_none(self):
        return VendorProfile.objects.filter(user=self.request.user).first()

    def get_queryset(self):
        profile = self._get_profile_or_none()
        if not profile:
            return VerificationDocument.objects.none()
        return VerificationDocument.objects.filter(vendor=profile).order_by(
            "-uploaded_at"
        )

    def create(self, request, *args, **kwargs):
        profile = self._get_profile_or_none()
        if not profile:
            return Response(
                {"detail": "Create your vendor profile before uploading document."},status=status.HTTP_200_OK
            )
        if profile.verification_status == VerificationStatus.SUSPENDED:
            return Response(
                {
                    "detail": "Your vendor account is suspended. Contact support to resolve."
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        profile = self._get_profile_or_none()
        serializer.save(vendor=profile)


class VendorDocumentDetailView(generics.RetrieveDestroyAPIView):
    serializer_class = VerificationDocumentSerializer
    permission_classes = [permissions.IsAuthenticated, IsVendor]

    def get_queryset(self):
        profile = VendorProfile.objects.filter(user=self.request.user).first()
        if not profile:
            return VerificationDocument.objects.none()
        return VerificationDocument.objects.filter(vendor=profile)

    def destroy(self, request, *args, **kwargs):
        doc = self.get_object()
        if doc.status != VerificationStatus.PENDING:
            return Response(
                {"detail": "Only PENDING documents can be deleted."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().destroy(request, *args, **kwargs)
