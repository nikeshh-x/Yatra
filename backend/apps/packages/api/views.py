from rest_framework import filters, generics, permissions

from apps.packages.models import Package
from apps.packages.api.serializers import PackageDetailSerializer, PackageListSerializer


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

        min_price = params.get('min_price')
        if min_price:
            try:
                qs = qs.filter(price__gte=min_price)
            except (ValueError, TypeError):
                pass

        max_price = params.get('max_price')
        if max_price:
            try:
                qs = qs.filter(price__lte=max_price)
            except (ValueError, TypeError):
                pass

        duration_max = params.get('duration_max')
        if duration_max and duration_max.isdigit():
            qs = qs.filter(duration_days__lte=int(duration_max))

        return qs.order_by('-created_at')


class PackageDetailView(generics.RetrieveAPIView):
    serializer_class = PackageDetailSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = 'slug'

    def get_queryset(self):
        return _public_package_queryset()

