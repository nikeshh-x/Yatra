from django.urls import path
from apps.payouts.api.views import (
    AdminCommissionRuleDetailView,
    AdminCommissionRuleListCreateView,
    
)

app_name = "admin_commission_rules"

urlpatterns = [
    path("", AdminCommissionRuleListCreateView.as_view(), name="commission-rule-list"),
    path(
        "<uuid:id>/",
        AdminCommissionRuleDetailView.as_view(),
        name="commission-rule-detail",
    ),
]
