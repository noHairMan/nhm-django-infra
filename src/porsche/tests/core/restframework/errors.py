from django.conf import settings
from django.db import IntegrityError
from rest_framework.test import APIClient

from porsche.core.restframework.response import PorscheResponse
from porsche.core.restframework.test import PorscheAPITestCase
from porsche.core.restframework.views import exception_handler
from porsche.models.enums import BusinessCode


class TestErrorMessages(PorscheAPITestCase):
    def assert_error(self, response, message: str):
        body = response.json()
        self.assertEqual(body["code"], BusinessCode.BAD_REQUEST, body)
        self.assertEqual(body["message"], message)

    def test_not_authenticated(self):
        self.assert_error(APIClient().get("/api/tag/"), "Authentication credentials were not provided.")

    def test_method_not_allowed(self):
        self.assert_error(self.client.post("/api/role/"), 'Method "POST" not allowed.')

    def test_unsupported_media_type(self):
        self.login_as_admin()
        response = self.client.post("/api/tag/create/", "x", content_type="text/plain")
        self.assert_error(response, 'Unsupported media type "text/plain" in request.')

    def test_integrity_error_hides_database_details(self):
        with self.assertLogs(settings.APP, level="ERROR"):
            response = exception_handler(IntegrityError("UNIQUE constraint failed: secret"), {})
        self.assertEqual(response.data["code"], BusinessCode.BAD_REQUEST)
        self.assertEqual(response.data["message"], "Data conflict")

    def test_response_accepts_integer_code(self):
        response = PorscheResponse(code=1)
        self.assertEqual(response.data["code"], BusinessCode.BAD_REQUEST)
        self.assertEqual(response.data["message"], BusinessCode.BAD_REQUEST.label)
