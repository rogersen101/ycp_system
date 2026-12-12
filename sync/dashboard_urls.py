from django.urls import path
from .dashboard_views import sync_dashboard

urlpatterns = [
    path("", sync_dashboard, name="sync_dashboard"),
]
