from django.contrib import admin
from .models import District, Province, TourismZone

class DistrictInline(admin.TabularInline):
    model = District
    extra = 1
    fields = ['name', 'name_nepali', 'code', 'is_active']
    show_change_link = True

@admin.register(Province)
class ProvinceAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'is_active','district_count']
    list_filter = ['is_active']
    search_fields = ['name', 'code', 'name_nepali']
    ordering = ['name']
    inlines = [DistrictInline]

    @admin.display(description='Districts')
    def district_count(self, obj):
        return obj.districts.count()


@admin.register(District)
class DistrictAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'province','is_active']
    list_filter = ['is_active', 'province']
    search_fields = ['name', 'code', 'name_nepali']
    ordering = ['name', 'province__name']
    autocomplete_fields = ['province']

@admin.register(TourismZone)
class TourismZoneAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'district','is_active']
    list_filter = ['is_active', 'district__province']
    search_fields = ['name', 'code', 'description']
    ordering = ['name']
    autocomplete_fields = ['district']