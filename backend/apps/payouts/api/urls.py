from django.urls import path
from apps.payouts.api.views import VendorEarningsView, VendorLedgerListView

app_name = 'vendor_payouts'

urlpatterns = [
    path('earnings/', VendorEarningsView.as_view(), name='vendor-earnings'),
    path('ledger/', VendorLedgerListView.as_view(), name='vendor-ledgers'),
]
