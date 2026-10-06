from django.urls import path
from .views import (
    DistrictListView,
    DistrictDetailView,
    ProvinceListView,
    ProvinceDetailView,
    TourismZoneListView,
    TourismZoneDetailView,
)

app_name = 'locations'


urlpatterns = [
    path('provinces/', ProvinceListView.as_view(), name='province-list'),
    path('provinces/<int:id>', ProvinceDetailView.as_view(), name='province-detail'),
    path('districts/', DistrictListView.as_view(), name='district-list'),
    path('districts/<int:id>', DistrictDetailView.as_view(), name='district-detail'),
    path('zones/', TourismZoneListView.as_view(), name='zones-list'),
    path('zones/<int:id>.', TourismZoneDetailView.as_view(), name='zones-detail'),
]

