from django.urls import path
from .views import VendorMe

app_name = 'vendors'

urlpatterns = [
    path('me/', VendorMe.as_view(), name='vendor-me'),
]
