from django.urls import path
from .views import SyncOperationDetailView, SyncOperationListCreateView

app_name = "sync"
urlpatterns = [
    path("operations/", SyncOperationListCreateView.as_view(), name="operation_list"),
    path("operations/<uuid:operation_id>/", SyncOperationDetailView.as_view(),
         name="operation_detail"),
         
]
