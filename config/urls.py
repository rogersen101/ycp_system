from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from core.views import dashboard
from config.pwa import service_worker

urlpatterns = [
    path("admin/", admin.site.urls),
    path("service-worker.js", service_worker, name="service_worker"),
    path("", dashboard, name="dashboard"),
    path("accounts/", include("accounts.urls")),
    path("learning/", include("learning.urls")),
    path("teams/", include("teams.urls")),
    path("assessments/", include("assessments.urls")),
    path("projects/", include("projects.urls")),
    path("evidence/", include("evidence.urls")),
    path("notifications/", include("notifications.urls")),
    path("recognition/", include("recognition.urls")),
    path("sync/api/", include("sync.urls")),
    path("sync/", include("sync.dashboard_urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
