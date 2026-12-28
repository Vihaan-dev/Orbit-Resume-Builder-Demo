from django.core.cache import caches
from django.test import RequestFactory, SimpleTestCase, override_settings

from resume_builder.demo import _allowed, _ip_key


class DemoLimitTests(SimpleTestCase):
    def setUp(self):
        caches["demo_quota"].clear()
        self.factory = RequestFactory()

    def tearDown(self):
        caches["demo_quota"].clear()

    def test_bucket_exhaustion_and_isolation(self):
        self.assertTrue(_allowed("first", 2))
        self.assertTrue(_allowed("first", 2))
        self.assertFalse(_allowed("first", 2))
        self.assertTrue(_allowed("second", 2))

    @override_settings(ORBIT_RENDER_INGRESS=False)
    def test_direct_ignores_forwarded_headers(self):
        request = self.factory.get("/", REMOTE_ADDR="127.0.0.1",
                                   HTTP_CF_CONNECTING_IP="192.0.2.1")
        other = self.factory.get("/", REMOTE_ADDR="127.0.0.1")
        self.assertEqual(_ip_key(request), _ip_key(other))

    @override_settings(ORBIT_RENDER_INGRESS=True)
    def test_render_requires_valid_ingress_address(self):
        self.assertIsNone(_ip_key(self.factory.get("/", HTTP_X_FORWARDED_FOR="192.0.2.1")))
        self.assertIsNone(_ip_key(self.factory.get("/", HTTP_CF_CONNECTING_IP="bad")))
        self.assertIsNotNone(_ip_key(self.factory.get("/", HTTP_CF_CONNECTING_IP="192.0.2.1")))


from django.core.management import call_command
from django.test import Client, TestCase


class DemoStarterTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_templates", verbosity=0)

    def test_each_session_gets_one_editable_starter(self):
        caches["demo_quota"].clear()
        first = Client(enforce_csrf_checks=True)
        second = Client(enforce_csrf_checks=True)
        self.assertEqual(first.get("/home").status_code, 200)
        self.assertEqual(second.get("/home").status_code, 200)
        a = first.get("/api/resumes/").json()["results"]
        b = second.get("/api/resumes/").json()["results"]
        self.assertEqual(len(a), 1)
        self.assertEqual(len(b), 1)
        self.assertNotEqual(a[0]["id"], b[0]["id"])
        detail = first.get(f"/api/resumes/{a[0]['id']}/").json()
        self.assertTrue(any(s["entries"] for s in detail["sections"]))
        self.assertEqual(second.get(f"/api/resumes/{a[0]['id']}/").status_code, 404)
        csrf = first.cookies["csrftoken"].value
        self.assertEqual(first.post("/api/resumes/", HTTP_X_CSRFTOKEN=csrf).status_code, 403)
        self.assertEqual(first.post(f"/api/resumes/{a[0]['id']}/duplicate/",
                                    HTTP_X_CSRFTOKEN=csrf).status_code, 403)
        self.assertEqual(first.delete(f"/api/resumes/{a[0]['id']}/",
                                      HTTP_X_CSRFTOKEN=csrf).status_code, 403)
