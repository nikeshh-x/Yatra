from django.urls import path
from apps.payouts.api.views import (
    VendorEarningsView,
    VendorLedgerListView,
    VendorPayoutDetailView,
    VendorPayoutListCreateView,
)

app_name = "vendor_payouts"

urlpatterns = [
    path("earnings/", VendorEarningsView.as_view(), name="vendor-earnings"),
    path("ledger/", VendorLedgerListView.as_view(), name="vendor-ledger"),
    path("payouts/", VendorPayoutListCreateView.as_view(), name="vendor-payout-list"),
    path(
        "payouts/<str:payout_number>/",
        VendorPayoutDetailView.as_view(),
        name="vendor-payout-detail",
    ),
]
