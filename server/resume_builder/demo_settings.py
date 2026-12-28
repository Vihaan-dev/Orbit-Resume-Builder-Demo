"""Dedicated settings for the same-origin guest demo."""

import os
from urllib.parse import urlsplit

os.environ.setdefault("DJANGO_DEBUG", "False")
os.environ.setdefault(
    "DJANGO_ALLOWED_HOSTS", os.environ.get("RENDER_EXTERNAL_HOSTNAME", "localhost,127.0.0.1")
)
os.environ.setdefault("FRONTEND_URLS", "")

from .settings import *  # noqa: F403

ORBIT_DEMO = True
ORBIT_RENDER_INGRESS = env.bool("ORBIT_RENDER_INGRESS", default=False)
ROOT_URLCONF = "resume_builder.demo_urls"
INSTALLED_APPS = [app for app in INSTALLED_APPS if app != "ssoAuth"]
DATABASES["default"]["NAME"] = env("ORBIT_DEMO_DB", default=str(BASE_DIR / "demo.sqlite3"))
DATA_UPLOAD_MAX_MEMORY_SIZE = 48 * 1024
SESSION_COOKIE_AGE = 7200
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_COOKIE_SECURE = env.bool("ORBIT_DEMO_HTTPS", default=True)
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
SESSION_COOKIE_SAMESITE = CSRF_COOKIE_SAMESITE = "Strict"
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = SESSION_COOKIE_SECURE
SECURE_REDIRECT_EXEMPT = [r"^healthz$"]
X_FRAME_OPTIONS = "DENY"
ORBIT_LOCAL_TEX = env.bool("ORBIT_LOCAL_TEX", default=False)
ORBIT_RENDERER_URL = env("ORBIT_RENDERER_URL", default="")
ORBIT_RENDERER_TOKEN = env("ORBIT_RENDERER_TOKEN", default="")
if SESSION_COOKIE_SECURE and (ORBIT_LOCAL_TEX or not ORBIT_RENDERER_URL):
    raise RuntimeError("The HTTPS demo requires a separate TeX renderer.")
if ORBIT_RENDERER_URL:
    origin = urlsplit(ORBIT_RENDERER_URL)
    if (origin.scheme != "https" or not origin.hostname or origin.username
            or origin.path not in {"", "/"} or origin.query or origin.fragment):
        raise RuntimeError("ORBIT_RENDERER_URL must be an HTTPS origin.")
    if len(ORBIT_RENDERER_TOKEN) < 32:
        raise RuntimeError("Set a shared renderer token with at least 32 characters.")

CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                "LOCATION": "orbit-demo-pdf"},
    "demo_quota": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache",
                   "LOCATION": "orbit-demo-quota", "OPTIONS": {"MAX_ENTRIES": 10000}},
}
