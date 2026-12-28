"""Dedicated WSGI TeX worker; it receives no model keys or database."""

import base64
import json
import os
from hmac import compare_digest
from pathlib import Path

from local_tex import compile_local

TOKEN = os.environ["ORBIT_RENDERER_TOKEN"].encode("ascii")
if len(TOKEN) < 32:
    raise RuntimeError("Set a shared renderer token with at least 32 characters.")
ASSETS = Path(__file__).resolve().parent


def reply(start_response, status, payload):
    body = json.dumps(payload).encode()
    start_response(status, [
        ("Content-Type", "application/json"), ("Content-Length", str(len(body))),
        ("Cache-Control", "no-store"),
    ])
    return [body]


def application(environ, start_response):
    method, path = environ["REQUEST_METHOD"], environ["PATH_INFO"]
    if method == "GET" and path == "/healthz":
        return reply(start_response, "200 OK", {"status": "ok"})
    if method != "POST" or path != "/compile":
        return reply(start_response, "404 Not Found", {"error": "Not found"})
    auth = environ.get("HTTP_AUTHORIZATION", "").encode("latin-1")
    if not compare_digest(auth, b"Bearer " + TOKEN):
        return reply(start_response, "401 Unauthorized", {"error": "Unauthorized"})
    try:
        size = int(environ.get("CONTENT_LENGTH") or 0)
        if not 0 < size <= 768 * 1024:
            return reply(start_response, "413 Content Too Large", {"error": "Invalid size"})
        task = json.loads(environ["wsgi.input"].read(size))
        latex, read_pdf = task["latex"], task["read_pdf"]
        if not isinstance(latex, str) or not isinstance(read_pdf, bool):
            raise ValueError("Invalid request")
    except (TypeError, ValueError, KeyError):
        return reply(start_response, "400 Bad Request", {"error": "Invalid request"})
    try:
        pdf, log = compile_local(latex, read_pdf=read_pdf, asset_directory=ASSETS)
    except (OSError, RuntimeError):
        return reply(start_response, "422 Unprocessable Content", {"error": "Compilation failed"})
    return reply(start_response, "200 OK", {
        "pdf": base64.b64encode(pdf).decode("ascii"), "log": log[-128000:],
    })
