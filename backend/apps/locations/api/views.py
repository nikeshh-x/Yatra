from rest_framework import generics, permissions
from .serializers import DistrictSerializer, ProvinceSerializer, TourismZoneSerializer
from apps.locations.models import Province, District, TourismZone


class ProvinceListView(generics.ListAPIView):
    serializer_class = ProvinceSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return (
            Province.objects.filter(is_active=True)
            .prefetch_related("districts")
            .order_by("name")
        )


class ProvinceDetailView(generics.RetrieveAPIView):
    serializer_class = ProvinceSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = 'id'

    def get_queryset(self):
        return Province.objects.filter(is_active=True).prefetch_related("districts")


class DistrictListView(generics.ListAPIView):
    serializer_class = DistrictSerializer
    permission_classes = [permissions.AllowAny]
    
    def get_queryset(self):
        qs = (
            District.objects.filter(is_active=True)
            .select_related("province")
            .prefetch_related("tourism_zones")
            .order_by("province__name", "name")
        )
        province_param = self.request.query_params.get("province")
        if province_param:
            if province_param.isdigit():
                qs = qs.filter(province_id=int(province_param))
            else:
                qs = qs.filter(province__code__iexact=province_param)

        return qs


class DistrictDetailView(generics.RetrieveAPIView):
    serializer_class = DistrictSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = 'id'

    def get_queryset(self):
        return (
            District.objects.filter(is_active=True)
            .select_related("province")
            .prefetch_related("tourism_zones")
        )


class TourismZoneListView(generics.ListAPIView):
    serializer_class = TourismZoneSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        qs = (
            TourismZone.objects.filter(is_active=True)
            .select_related("district", "district__province")
            .order_by("name")
        )
        district_param = self.request.query_params.get("district")
        if district_param and district_param.isdigit():
            qs = qs.filter(district_id=int(district_param))

        return qs


class TourismZoneDetailView(generics.RetrieveAPIView):
    serializer_class = TourismZoneSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = 'id'

    def get_queryset(self):
        return TourismZone.objects.filter(is_active=True).select_related(
            "district", "district__province"
        )
