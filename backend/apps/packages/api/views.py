from rest_framework import filters, generics, permissions, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from common.permissions import IsVendor

from apps.packages.models import Package, PackageImage
from apps.packages.api.serializers import (
    PackageDetailSerializer,
    PackageListSerializer,
    PackageCreateSerializer,
    PackageUpdateSerializer,
    PackageImageSerializer,
)


# base queryset for pubic access
def _public_package_queryset():
    return (
        Package.objects.filter(is_active=True, vendor__verification_status="APPROVED")
        .select_related("vendor", "zone")
        .prefetch_related("images")
    )


class PackageListView(generics.ListAPIView):
    serializer_class = PackageListSerializer
    permission_classes = [permissions.AllowAny]
    filter_backends = [filters.SearchFilter]
    search_fields = ("title", "description")

    def get_queryset(self):
        qs = _public_package_queryset()
        params = self.request.query_params

        category = params.get("category")
        if category:
            qs = qs.filter(category=category.upper())

        zone = params.get("zone")
        if zone and zone.isdigit():
            qs = qs.filter(zone_id=int(zone))

        vendor = params.get("vendor")
        if vendor:
            qs = qs.filter(vendor_id=vendor)

        min_price = params.get("min_price")
        if min_price:
            try:
                qs = qs.filter(price__gte=min_price)
            except (ValueError, TypeError):
                pass

        max_price = params.get("max_price")
        if max_price:
            try:
                qs = qs.filter(price__lte=max_price)
            except (ValueError, TypeError):
                pass

        duration_max = params.get("duration_max")
        if duration_max and duration_max.isdigit():
            qs = qs.filter(duration_days__lte=int(duration_max))

        return qs.order_by("-created_at")


class PackageDetailView(generics.RetrieveAPIView):
    serializer_class = PackageDetailSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = "slug"

    def get_queryset(self):
        return _public_package_queryset()


# helpers for vendor-owned views
def _get_approved_vendor(request):
    profile = getattr(request.user, "vendor_profile", None)
    if profile is None:
        return None
    if profile.verification_status != "APPROVED":
        return None
    return profile


def _get_vendor_profile_or_none(request):
    return getattr(request.user, "vendor_profile", None)


# Vendor own package
class VendorPackageListCreateView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated, IsVendor]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    filter_backends = [filters.SearchFilter]
    search_fields = ("title", "description")

    def get_serializer_class(self):
        if self.request.method == "POST":
            return PackageCreateSerializer
        return PackageDetailSerializer

    def get_queryset(self):
        profile = _get_vendor_profile_or_none(self.request)
        if not profile:
            return Package.objects.none()
        return (
            Package.objects.filter(vendor=profile)
            .select_related("vendor", "zone")
            .prefetch_related("images")
            .order_by("-created_at")
        )

    def create(self, request, *args, **kwargs):
        profile = _get_approved_vendor(request)
        if profile is None:
            return Response(
                {
                    "detail": "Your vendor profile must be APPROVED before creating packages"
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = PackageCreateSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)
        package = serializer.save()
        return Response(
            PackageDetailSerializer(package, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class VendorPackageDetailView(generics.RetrieveUpdateDestroyAPIView):
    permission_classes = [permissions.IsAuthenticated, IsVendor]
    parser_classes = [JSONParser, MultiPartParser, FormParser]
    lookup_field = "slug"

    def get_serializer_class(self):
        if self.request.method in ("PUT", "PATCH"):
            return PackageUpdateSerializer
        return PackageDetailSerializer

    def get_queryset(self):
        profile = _get_vendor_profile_or_none(self.request)
        if not profile:
            return Package.objects.none()
        return (
            Package.objects.filter(vendor=profile)
            .select_related("vendor", "zone")
            .prefetch_related("images")
        )

    def update(self, request, *args, **kwargs):
        if _get_approved_vendor(request) is None:
            return Response(
                {"detail": "Only APPROVED vendors can modify packages."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        if _get_approved_vendor(request) is None:
            return Response(
                {"detail": "Only APPROVED vendors can delete packages."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().destroy(request, *args, **kwargs)


def _get_own_package(request, slug):
    profile = _get_vendor_profile_or_none(request)
    if not profile:
        return None
    return Package.objects.filter(vendor=profile, slug=slug).first()


class VendorPackageImageListCreateView(generics.ListCreateAPIView):
    serializer_class = PackageImageSerializer
    permission_classes = [permissions.IsAuthenticated, IsVendor]
    parser_classes = [MultiPartParser, FormParser]

    def _package(self):
        return _get_own_package(self.request, self.kwargs["slug"])

    def get_queryset(self):
        pkg = self._package()
        if pkg is None:
            return PackageImage.objects.none()
        return pkg.images.order_by("-is_primary", "-uploaded_at")

    def create(self, request, *args, **kwargs):
        pkg = self._package()
        if pkg is None:
            return Response(
                {"detail": "Package not found"},
                status=status.HTTP_404_NOT_FOUND,
            )
        if _get_approved_vendor(request) is None:
            return Response(
                {"detail": "Only APPROVED vendors can upload package images."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().create(request, *args, **kwargs)

    def perform_create(self, serializer):
        pkg = self._package()
        serializer.save(package=pkg)


class VendorPackageImageDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = PackageImageSerializer
    permission_classes = [permissions.IsAuthenticated, IsVendor]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    lookup_field = "id"

    def get_queryset(self):
        pkg = _get_own_package(self.request, self.kwargs["slug"])
        if pkg is None:
            return PackageImage.objects.none()
        return pkg.images.all()

    def update(self, request, *args, **kwargs):
        if _get_approved_vendor(request) is None:
            return Response(
                {"detail": "Only APPROVED vendors can modify package images."},
                status=status.HTTP_403_FORBIDDEN,
            )
        allowed = {"is_primary"}
        if not set(request.data.keys()).issubset(allowed):
            return Response(
                {"detail": f"Only {sorted(allowed)} can be updated."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        if _get_approved_vendor(request) is None:
            return Response(
                {"detail": "Only APPROVED vendors can delete package images."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().destroy(request, *args, **kwargs)
