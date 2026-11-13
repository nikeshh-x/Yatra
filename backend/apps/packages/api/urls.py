from django.urls import path
from apps.packages.api.views import PackageListView, PackageDetailView

app_name = 'packages'

urlpatterns = [
    path('',PackageListView.as_view(), name='package-list'),
    path('<slug:slug>/',PackageDetailView.as_view(), name='package-detail'),
]
