from rest_framework import serializers
from apps.locations.models import District, Province, TourismZone


# Slim : minimal info used for nesting
class ProvinceSlimSerializer(serializers.ModelSerializer):
    class Meta:
        model = Province
        fields = ("id", "name", "code")


class DistrictSlimSerializer(serializers.ModelSerializer):
    province = ProvinceSlimSerializer(read_only=True)

    class Meta:
        model = District
        fields = ("id", "name", "code", "province")


# Full Serializer
class ProvinceSerializer(serializers.ModelSerializer):
    districts = serializers.SerializerMethodField()

    class Meta:
        model = Province
        fields = ["id", "name", "name_nepali", "code", "is_active", "districts"]

    def get_districts(self, obj):
        return DistrictSlimSerializer(obj.districts.all(), many=True).data


class DistrictSerializer(serializers.ModelSerializer):
    province = ProvinceSlimSerializer(read_only=True)
    tourism_zones = serializers.SerializerMethodField()

    class Meta:
        model = District
        fields = [
            "id",
            "name",
            "name_nepali",
            "code",
            "is_active",
            "province",
            "tourism_zones",
        ]

    def get_tourism_zones(self, obj):
        zones = obj.tourism_zones.all()
        return [{"id": z.id, "name": z.name, "code": z.code} for z in zones]

class TourismZoneSerializer(serializers.ModelSerializer):
    district = DistrictSlimSerializer(read_only=True)

    class Meta:
        model = TourismZone
        fields = [
            'id',
            'name',
            'code',
            'description',
            'is_active',
            'district',
        ]