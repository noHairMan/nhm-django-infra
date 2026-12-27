from django.db import connection, models
from django.db.models import ProtectedError
from django.test.utils import isolate_apps

from porsche.core.django.db.models import PorscheForeignKey, PorscheModel
from porsche.core.restframework.test import PorscheAPITestCase
from porsche.models import Company, CompanyTag, Role, Tag, User


class TestSoftDeleteRelations(PorscheAPITestCase):
    def test_protect_keeps_everything(self):
        role = Role.objects.get(name=Role.BuiltInName.USER)
        with self.assertRaises(ProtectedError):
            role.delete()
        self.assertTrue(Role.objects.filter(pk=role.pk).exists())
        self.assertTrue(User.objects.filter(username="sdet").exists())

    def test_counts_are_accumulated(self):
        company = Company.objects.create(name="c")
        for name in ("a", "b"):
            tag = Tag.objects.create(name=name, category=Tag.Category.COMPANY)
            CompanyTag.objects.create(company=company, tag=tag)
        self.assertEqual(company.delete(), (3, {"porsche.Company": 1, "porsche.CompanyTag": 2}))


class TestSoftDeleteOnDelete(PorscheAPITestCase):
    """使用仅存在于测试中的模型覆盖项目模型没有用到的关系类型。"""

    @classmethod
    def setUpClass(cls):
        with isolate_apps("porsche"):

            class Parent(PorscheModel):
                pass

            class Profile(PorscheModel):
                parent = models.OneToOneField(Parent, on_delete=models.CASCADE)

            class Nullable(PorscheModel):
                parent = PorscheForeignKey(Parent, on_delete=models.SET_NULL, null=True)

            class Ignored(PorscheModel):
                parent = PorscheForeignKey(Parent, on_delete=models.DO_NOTHING)

            class Child(PorscheModel):
                parent = PorscheForeignKey(Parent, on_delete=models.CASCADE)

            class Guard(PorscheModel):
                child = PorscheForeignKey(Child, on_delete=models.PROTECT)

        cls.parent_model, cls.profile_model, cls.nullable_model = Parent, Profile, Nullable
        cls.ignored_model, cls.child_model, cls.guard_model = Ignored, Child, Guard
        cls.test_models = [Parent, Profile, Nullable, Ignored, Child, Guard]
        # SQLite 不允许在事务中改表结构，必须在 TestCase 开启事务之前建表
        with connection.schema_editor() as editor:
            for model in cls.test_models:
                editor.create_model(model)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        with connection.schema_editor() as editor:
            for model in reversed(cls.test_models):
                editor.delete_model(model)

    def test_one_to_one_set_null_and_do_nothing(self):
        parent = self.parent_model.objects.create()
        profile = self.profile_model.objects.create(parent=parent)
        nullable = self.nullable_model.objects.create(parent=parent)
        ignored = self.ignored_model.objects.create(parent=parent)

        count, _ = parent.delete()

        self.assertEqual(count, 2)
        self.assertTrue(self.profile_model._objects.get(pk=profile.pk).deleted)
        self.assertIsNone(self.nullable_model.objects.get(pk=nullable.pk).parent_id)
        self.assertEqual(self.ignored_model.objects.get(pk=ignored.pk).parent_id, parent.uid)

    def test_nested_protect_rolls_back_the_whole_cascade(self):
        parent = self.parent_model.objects.create()
        child = self.child_model.objects.create(parent=parent)
        self.guard_model.objects.create(child=child)

        with self.assertRaises(ProtectedError):
            parent.delete()

        self.assertFalse(self.parent_model._objects.get(pk=parent.pk).deleted)
        self.assertFalse(self.child_model._objects.get(pk=child.pk).deleted)
