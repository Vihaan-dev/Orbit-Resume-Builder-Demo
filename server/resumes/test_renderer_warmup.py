from unittest.mock import MagicMock, patch

import requests
from django.test import SimpleTestCase, override_settings

from resume_builder.remote_tex import RendererUnavailable, compile_remote


@override_settings(ORBIT_RENDERER_URL="https://renderer.example", ORBIT_RENDERER_TOKEN="test")
class RendererWarmupTests(SimpleTestCase):
    @patch("resume_builder.remote_tex.requests.post")
    def test_gateway_errors_are_retryable(self, post):
        response = MagicMock()
        response.__enter__.return_value = response
        response.status_code = 503
        post.return_value = response
        with self.assertRaises(RendererUnavailable):
            compile_remote("test", read_pdf=True)

    @patch("resume_builder.remote_tex.requests.post")
    def test_connection_failure_is_retryable(self, post):
        post.side_effect = requests.ConnectionError()
        with self.assertRaises(RendererUnavailable):
            compile_remote("test", read_pdf=True)

    @patch("resume_builder.remote_tex.requests.post")
    def test_invalid_document_is_not_reported_as_warming(self, post):
        response = MagicMock()
        response.__enter__.return_value = response
        response.status_code = 422
        post.return_value = response
        with self.assertRaises(RuntimeError) as error:
            compile_remote("test", read_pdf=True)
        self.assertNotIsInstance(error.exception, RendererUnavailable)
