from importlib import import_module
from unittest.mock import MagicMock

from django.apps import apps as django_apps
from django.db import IntegrityError, transaction

from porsche.core.restframework.test import PorscheAPITestCase
from porsche.models import Company, Role, Tag, User


class TestUniqueConstraints(PorscheAPITestCase):
    def assert_unique(self, create):
        first = create()
        with self.assertRaises(IntegrityError), transaction.atomic():
            create()
        # 软删除后允许再次使用相同的值
        first.delete()
        create()

    def test_company_name(self):
        self.assert_unique(lambda: Company.objects.create(name="c"))

    def test_tag_name_and_category(self):
        self.assert_unique(lambda: Tag.objects.create(name="t", category=Tag.Category.COMPANY))

    def test_user_email_and_phone(self):
        role = Role.objects.get(name=Role.BuiltInName.USER)
        names = iter("abcdefgh")
        for field, value in (("email", "same" + chr(64) + "example.com"), ("phone", "13700000000")):
            with self.subTest(field=field):
                self.assert_unique(lambda: User.objects.create(username=next(names), role=role, **{field: value}))

    def test_blank_email_and_phone_may_repeat(self):
        role = Role.objects.get(name=Role.BuiltInName.USER)
        for username in ("blank1", "blank2"):
            User.objects.create(username=username, role=role)


class TestDuplicateCheckMigration(PorscheAPITestCase):
    migration = import_module("porsche.migrations.0004_unique_constraints")

    @staticmethod
    def fake_apps(rows: list[dict]):
        apps = MagicMock()
        queryset = apps.get_model.return_value._base_manager.using.return_value.filter.return_value
        queryset.exclude.return_value = queryset
        queryset.values.return_value.annotate.return_value.filter.return_value.order_by.return_value = rows
        return apps

    def test_passes_without_duplicates(self):
        self.migration.check_duplicates(django_apps, MagicMock(**{"connection.alias": "default"}))

    def test_aborts_and_lists_duplicates(self):
        with self.assertRaisesMessage(RuntimeError, "Company {'name': 'c', 'total': 2}"):
            self.migration.check_duplicates(self.fake_apps([{"name": "c", "total": 2}]), MagicMock())
