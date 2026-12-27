import base64

from rest_framework.test import APIClient

from porsche.core.restframework.test import PorscheAPITestCase
from porsche.models import Role, User
from porsche.models.enums import BusinessCode


class TestUserInput(PorscheAPITestCase):
    def setUp(self):
        super().setUp()
        self.login_as_admin()
        self.role = Role.objects.get(name=Role.BuiltInName.USER)

    def create(self, username: str, **fields) -> dict:
        data = {
            "username": username,
            "password": "abcdefgh",
            "phone": "13900000001",
            "email": f"{username}" + chr(64) + "example.com",
            "role": str(self.role.uid),
        } | fields
        return self.client.post("/api/user/create/", data, format="json").json()

    def test_create_returns_uid(self):
        body = self.create("alice")
        self.assertEqual(body["data"]["uid"], str(User.objects.get(username="alice").uid))
        self.assertNotIn("password", body["data"])

        body = self.client.post("/api/tag/create/", {"name": "t", "category": "company"}, format="json").json()
        self.assertIn("uid", body["data"])

    def test_password_with_surrounding_spaces_can_log_in(self):
        password = " abcdefgh "
        self.assertEqual(self.create("alice", password=password)["code"], BusinessCode.SUCCESS)

        client = APIClient()
        token = base64.b64encode(f"alice:{password}".encode()).decode()
        client.credentials(HTTP_AUTHORIZATION=f"Basic {token}")
        self.assertEqual(client.get("/api/tag/").json()["code"], BusinessCode.SUCCESS)

    def test_phone_is_stored_normalized_and_stays_unique(self):
        self.assertEqual(self.create("alice", phone="139-0000-0001")["code"], BusinessCode.SUCCESS)
        self.assertEqual(User.objects.get(username="alice").phone, "13900000001")
        self.assertEqual(self.create("bob", phone="139 0000 0001")["code"], BusinessCode.BAD_REQUEST)

        self.assertEqual(self.create("carol", phone="1-3-9-0-0-0-0-0-0-0-2")["code"], BusinessCode.SUCCESS)
        self.assertEqual(User.objects.get(username="carol").phone, "13900000002")

    def test_update_validates_username(self):
        self.create("alice")
        user = User.objects.get(username="alice")
        url = f"/api/user/{user.uid}/partial_update/"
        body = self.client.post(url, {"username": "a b/<x>"}, format="json").json()
        self.assertEqual(body["code"], BusinessCode.BAD_REQUEST, body)

    def test_soft_deleted_username_stays_reserved(self):
        self.create("alice")
        User.objects.get(username="alice").delete()

        body = self.create("alice", phone="13900000002", email="new" + chr(64) + "example.com")
        self.assertEqual(body["code"], BusinessCode.BAD_REQUEST, body)
        self.assertIn("username", body["message"])

    def test_create_superuser_without_password(self):
        role = Role.objects.get(name=Role.BuiltInName.ADMIN)
        user = User.objects.create_superuser("root", role=role.uid)
        self.assertFalse(user.has_usable_password())
