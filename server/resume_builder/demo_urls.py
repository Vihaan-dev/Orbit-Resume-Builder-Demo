"""Only the guest résumé API and original frontend are mounted."""

from django.conf import settings
from django.http import FileResponse, Http404, JsonResponse
from django.urls import include, path, re_path
from django.views.decorators.csrf import ensure_csrf_cookie

from .demo import ensure_guest

DIST = (settings.BASE_DIR.parent / "client" / "dist").resolve()


@ensure_csrf_cookie
def frontend(request, asset="index.html"):
    file = (DIST / asset).resolve()
    if not file.is_relative_to(DIST) or not file.is_file():
        raise Http404
    if asset == "index.html" and ensure_guest(request) is None:
        return JsonResponse({"message": "The demo is busy. Try again later."}, status=429)
    response = FileResponse(file.open("rb"))
    if asset == "index.html":
        response["Cache-Control"] = "private, no-store"
    return response


urlpatterns = [
    path("healthz", lambda request: JsonResponse({"status": "ok"})),
    path("api/resumes/", include("resumes.urls")),
    path("assets/<path:asset>", lambda request, asset: frontend(request, f"assets/{asset}")),
    path("favicon.svg", lambda request: frontend(request, "favicon.svg")),
    re_path(r"^(?:home/?|editor(?:/[a-f0-9-]+)?/?)?$", frontend),
]
