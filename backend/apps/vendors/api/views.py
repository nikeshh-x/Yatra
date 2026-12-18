from django.utils import timezone
from rest_framework import generics, permissions, status, filters
from rest_framework.response import Response
from common.permissions import IsVendor, IsAdmin
from apps.vendors.models import VendorProfile, VerificationDocument, VerificationStatus
from .serializers import (
    VendorProfileCreateSerializer,
    VendorProfileSerializer,
    VendorProfileUpdateSerializer,
    VerificationDocumentSerializer,
    VendorAdminSerializer,
    VendorRejectSerializer,
    VendorSuspendSerializer,
)

from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.views import APIView


def _notify_vendor_status_change(vendor, new_status, reason=""):
    from apps.notifications.services import send_notification
    from apps.notifications.models import NotificationType

    user = vendor.user
    business = vendor.business_name

    if new_status == "APPROVED":
        send_notification(
            user=user,
            type=NotificationType.VENDOR_APPROVED,
            title=f"You are verified - {business}",
            body=(
                f"Great news! Your vendor account for {business} has been approved. You can now create and publish packages on Yatra."
            ),
            data={
                "vendor_id": str(vendor.id),
                "business_name": business,
                "url": "/vendor/dashboard",
            },
        )

    elif new_status == "REJECTED":
        send_notification(
            user=user,
            type=NotificationType.VENDOR_REJECTED,
            title=f"Verification declined - {business}",
            body=(
                f"Your vendor account for {business} was not approved. Reason: {reason}. You can update your documents and re-apply."
            ),
            data={
                "vendor_id": str(vendor.id),
                "business_name": business,
                "reason": reason,
                "url": "/vendor/verification",
            },
        )

    elif new_status == "SUSPENDED":
        send_notification(
            user=user,
            type=NotificationType.VENDOR_SUSPENDED,
            title=f"Account suspended - {business}",
            body=(
                f"Your vendor account for {business} has been suspended. Reason: {reason}. Contact support to resolve."
            ),
            data={
                "vendor_id": str(vendor.id),
                "business_name": business,
                "reason": reason,
                "url": "/vendor/verification",
            },
        )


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
                {"detail": "Create your vendor profile before uploading document."},
                status=status.HTTP_200_OK,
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


class AdminVendorListView(generics.ListAPIView):
    serializer_class = VendorAdminSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdmin]
    filter_backends = [filters.SearchFilter]
    search_fields = (
        "business_name",
        "license_number",
        "pan_number",
        "user__email",
        "user__phone_number",
    )

    def get_queryset(self):
        qs = (
            VendorProfile.objects.select_related(
                "user", "district__province", "verified_by"
            )
            .prefetch_related("documents")
            .order_by("-created_at")
        )
        status_param = self.request.query_params.get("status")
        if status_param:
            qs = qs.filter(verification_status=status_param.upper())

        type_param = self.request.query_params.get("vendor_type")
        if type_param:
            qs = qs.filter(vendor_type=type_param.upper())

        district_param = self.request.query_params.get("district")
        if district_param and district_param.isdigit():
            qs = qs.filter(distrist_id=int(district_param))

        return qs


class AdminVendorDetailView(generics.RetrieveAPIView):
    serializer_class = VendorAdminSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdmin]

    def get_queryset(self):
        return VendorProfile.objects.select_related(
            "user", "district", "district__province", "verified_by"
        ).prefetch_related("documents")


class _AdminVendorActionBase(APIView):
    permission_classes = [permissions.IsAuthenticated, IsAdmin]
    new_status = None
    requires_reason = False

    def post(self, request, pk):
        try:
            vendor = VendorProfile.objects.get(pk=pk)
        except VendorProfile.DoesNotExist:
            return Response(
                {"detail": "Vendor not found"}, status=status.HTTP_404_NOT_FOUND
            )

        reason = ""
        if self.requires_reason:
            serializer = self._get_reason_serializer(data=request.data)
            serializer.is_valid(raise_excepation=True)
            reason = serializer.validated_data["reason"]

        vendor.verification_status = self.new_status
        vendor.verified_by = request.user
        vendor.verified_at = timezone.now()
        vendor.rejection_reason = reason if self.requires_reason else ""

        vendor.save(
            update_fields=[
                "verification_status",
                "verified_by",
                "verified_at",
                "rejection_reason",
                "updated_at",
            ]
        )
        _notify_vendor_status_change(
            vendor=vendor,
            new_status=self.new_status,
            reason=reason if self.requires_reason else "",
        )
        return Response(
            VendorAdminSerializer(vendor, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    def _get_reason_serializer(self, *args, **kwargs):
        raise NotImplementedError


class AdminVendorApproveView(_AdminVendorActionBase):
    """POST /api/v1/admin/vendors/{id}/approve/"""

    new_status = "APPROVED"
    requires_reason = False


class AdminVendorRejectView(_AdminVendorActionBase):
    """POST /api/v1/admin/vendors/{id}/reject/  body: {reason}"""

    new_status = "REJECTED"
    requires_reason = True

    def _get_reason_serializer(self, *args, **kwargs):
        return VendorRejectSerializer(*args, **kwargs)


class AdminVendorSuspendView(_AdminVendorActionBase):
    """POST /api/v1/admin/vendors/{id}/suspend/  body: {reason}"""

    new_status = "SUSPENDED"
    requires_reason = True

    def _get_reason_serializer(self, *args, **kwargs):
        return VendorSuspendSerializer(*args, **kwargs)
