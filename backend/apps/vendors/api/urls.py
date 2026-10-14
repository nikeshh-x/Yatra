from django.urls import path
from .views import VendorMeView, VendorDocumentListCreateView, VendorDocumentDetailView

app_name = "vendors"

urlpatterns = [
    path("me/", VendorMeView.as_view(), name="vendor-me"),
    path(
        "me/documents/", VendorDocumentListCreateView.as_view(), name="vendor-doc-list"
    ),
    path(
        "me/documents/<uuid:pk>/",
        VendorDocumentDetailView.as_view(),
        name="vendor-doc-detail",
    ),
]

"""
curl -X POST http://localhost:8000/api/vendors/me/documents/ \
  -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ0b2tlbl90eXBlIjoiYWNjZXNzIiwiZXhwIjoxNzkxOTcyNzAyLCJpYXQiOjE3OTE5NzE4MDIsImp0aSI6ImM5ZTc3ODllZDQ3ZjRjZmI5OTZhNzk1ZTk4MjhlYzc3IiwidXNlcl9pZCI6ImViOTJhZjhjLTMzMjEtNDk4Yy1hNmFiLWE5ZDZmNGNjNWQ1NCJ9.weN-6EnrkXlJ_Mn7Prl2ZglNcTTN5eIkfGGkWuZGCSc" \
  -F "doc_type=CITIZENSHIP" \
  -F "file=@/home/nikeshh-x/Downloads/Assets/Products/phone.png"
"""
