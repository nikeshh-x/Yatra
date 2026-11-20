"""
Payment URLs — mounted at /api/v1/payments/
"""
from django.urls import path

from .views import (
    PaymentDetailView,
    PaymentInitiateView,
    PaymentListView,
)

app_name = "payments"

urlpatterns = [
    path("initiate/", PaymentInitiateView.as_view(), name="payment-initiate"),
    path("", PaymentListView.as_view(), name="payment-list"),
    path("<str:payment_number>/", PaymentDetailView.as_view(), name="payment-detail"),
]