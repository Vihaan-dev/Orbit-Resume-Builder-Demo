"""Call the standalone renderer using server-only credentials."""

import base64
import json

import requests
from django.conf import settings


class RendererUnavailable(RuntimeError):
    """The remote service may be starting or temporarily unreachable."""


def compile_remote(latex, *, read_pdf):
    try:
        with requests.post(
            settings.ORBIT_RENDERER_URL.rstrip("/") + "/compile",
            headers={"Authorization": f"Bearer {settings.ORBIT_RENDERER_TOKEN}"},
            json={"latex": latex, "read_pdf": read_pdf},
            timeout=(10, 110), allow_redirects=False, stream=True,
        ) as response:
            if response.status_code in (502, 503, 504):
                raise RendererUnavailable("PDF renderer is starting or temporarily unavailable.")
            if response.status_code != 200:
                raise RuntimeError("The PDF renderer could not complete the request.")
            body = bytearray()
            for chunk in response.iter_content(64 * 1024):
                body.extend(chunk)
                if len(body) > 12 * 1024 * 1024:
                    raise RuntimeError("Renderer response exceeded its size limit.")
        output = json.loads(body)
        pdf = base64.b64decode(output["pdf"], validate=True)
        if read_pdf and not pdf.startswith(b"%PDF-"):
            raise ValueError("Expected PDF bytes")
        return pdf, output["log"]
    except (requests.ConnectionError, requests.Timeout) as exc:
        raise RendererUnavailable("PDF renderer is starting or temporarily unavailable.") from exc
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        raise RuntimeError("The PDF renderer could not complete the request.") from exc
