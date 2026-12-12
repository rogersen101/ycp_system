from pathlib import Path

from django.conf import settings
from django.http import HttpResponse, Http404


def service_worker(request):
    """
    Serve the service worker from the site root so it can control the full
    application scope. Do not cache this response.
    """
    worker_path = Path(settings.STATIC_ROOT) / "pwa" / "service-worker.js"
    if not worker_path.exists():
        # Development fallback to the project's static directory.
        worker_path = Path(settings.BASE_DIR) / "static" / "pwa" / "service-worker.js"

    if not worker_path.is_file():
        raise Http404("Service worker not found.")

    response = HttpResponse(
        worker_path.read_text(encoding="utf-8"),
        content_type="application/javascript; charset=utf-8",
    )
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    response["X-Content-Type-Options"] = "nosniff"
    return response
