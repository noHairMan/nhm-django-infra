from porsche.core.restframework.test import PorscheAPITestCase
from porsche.models import Company, Role, Tag, User
from porsche.models.enums import BusinessCode


def mail(name: str) -> str:
    return f"{name}@example.com"


class TestPermissions(PorscheAPITestCase):
    def setUp(self):
        super().setUp()
        self.admin_role = Role.objects.get(name=Role.BuiltInName.ADMIN)
        self.user_role = Role.objects.get(name=Role.BuiltInName.USER)
        self.me = User.objects.get(username="sdet")
        self.other = User.objects.create(
            username="other",
            email=mail("user0"),
            phone="13800000001",
            role=self.admin_role,
        )

    def post(self, url, data=None):
        return self.client.post(url, data or {}, format="json").json()

    def assert_denied(self, body):
        self.assertEqual(body["code"], BusinessCode.BAD_REQUEST, body)

    def assert_success(self, body):
        self.assertEqual(body["code"], BusinessCode.SUCCESS, body)

    def new_user_data(self):
        return {
            "username": "newbie",
            "password": "abcdefgh",
            "phone": "13800000002",
            "email": mail("user1"),
            "role": str(self.admin_role.uid),
        }

    def test_user_cannot_create_or_destroy_users(self):
        self.assert_denied(self.post("/api/user/create/", self.new_user_data()))
        self.assertFalse(User.objects.filter(username="newbie").exists())
        self.assert_denied(self.post(f"/api/user/{self.other.uid}/destroy/"))
        self.assert_denied(self.post(f"/api/user/{self.me.uid}/destroy/"))
        self.assertEqual(User.objects.filter(pk__in=[self.me.pk, self.other.pk]).count(), 2)

    def test_user_only_sees_and_edits_self(self):
        results = self.client.get("/api/user/").json()["data"]["results"]
        self.assertEqual([item["uid"] for item in results], [str(self.me.uid)])
        self.assert_denied(self.client.get(f"/api/user/{self.other.uid}/").json())
        self.assert_denied(self.post(f"/api/user/{self.other.uid}/partial_update/", {"email": mail("user2")}))
        self.other.refresh_from_db()
        self.assertEqual(self.other.email, mail("user0"))

        self.assert_success(self.post(f"/api/user/{self.me.uid}/partial_update/", {"email": mail("user3")}))
        self.me.refresh_from_db()
        self.assertEqual(self.me.email, mail("user3"))

    def test_user_cannot_change_own_role(self):
        url = f"/api/user/{self.me.uid}/partial_update/"
        self.assert_denied(self.post(url, {"role": str(self.admin_role.uid)}))
        self.me.refresh_from_db()
        self.assertEqual(self.me.role_id, self.user_role.uid)
        # 原样提交当前角色不算修改
        self.assert_success(self.post(url, {"role": str(self.user_role.uid)}))

    def test_user_can_read_but_not_write_company_and_tag(self):
        company = Company.objects.create(name="c")
        tag = Tag.objects.create(name="t", category=Tag.Category.COMPANY)
        self.assert_success(self.client.get("/api/company/").json())
        self.assert_success(self.client.get("/api/tag/").json())

        self.assert_denied(self.post("/api/company/create/", {"name": "new"}))
        self.assert_denied(self.post(f"/api/company/{company.uid}/update/", {"name": "new"}))
        self.assert_denied(self.post(f"/api/company/{company.uid}/partial_update/", {"name": "new"}))
        self.assert_denied(self.post(f"/api/company/{company.uid}/destroy/"))
        self.assert_denied(self.post("/api/tag/create/", {"name": "new", "category": "company"}))
        self.assert_denied(self.post(f"/api/tag/{tag.uid}/destroy/"))
        self.assertEqual(list(Company.objects.values_list("name", flat=True)), ["c"])
        self.assertEqual(list(Tag.objects.values_list("name", flat=True)), ["t"])

    def test_admin_can_write(self):
        self.login_as_admin()
        self.assert_success(self.post("/api/company/create/", {"name": "new"}))
        self.assert_success(self.post("/api/tag/create/", {"name": "new", "category": "company"}))
        self.assert_success(self.post("/api/user/create/", self.new_user_data()))
        self.assert_success(
            self.post(f"/api/user/{self.me.uid}/partial_update/", {"role": str(self.admin_role.uid)}),
        )
        self.assert_success(self.post(f"/api/user/{self.other.uid}/destroy/"))

    def test_superuser_is_admin(self):
        self.me.is_superuser = True
        self.me.save(update_fields=["is_superuser"])
        self.client.force_authenticate(self.me)
        self.assert_success(self.post("/api/company/create/", {"name": "new"}))
