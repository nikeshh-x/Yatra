from django.urls import path

from .views import (
    PaymentCallbackView,
    PaymentDetailView,
    PaymentInitiateView,
    PaymentListView,
    PaymentVerifyView,
)

app_name = "payments"

urlpatterns = [
    path("initiate/", PaymentInitiateView.as_view(), name="payment-initiate"),
    path("", PaymentListView.as_view(), name="payment-list"),
    path(
        "khalti/callback/",
        PaymentCallbackView.as_view(),
        name="payment-khalti-callback",
    ),
    path(
        "<str:payment_number>/verify/",
        PaymentVerifyView.as_view(),
        name="payment-verify",
    ),
    path("<str:payment_number>/", PaymentDetailView.as_view(), name="payment-detail"),
]
