from django.urls import path

from .views import (
    AdminPayoutApproveView,
    AdminPayoutDetailView,
    AdminPayoutFailView,
    AdminPayoutListCreateView,
    AdminPayoutSettleView,
)

app_name = "admin_payouts"

urlpatterns = [
    path("", AdminPayoutListCreateView.as_view(), name="payout-list-create"),
    path("<str:payout_number>/", AdminPayoutDetailView.as_view(), name="payout-detail"),
    path("<str:payout_number>/approve/", AdminPayoutApproveView.as_view(), name="payout-approve"),
    path("<str:payout_number>/settle/", AdminPayoutSettleView.as_view(), name="payout-settle"),
    path("<str:payout_number>/fail/", AdminPayoutFailView.as_view(), name="payout-fail"),
]