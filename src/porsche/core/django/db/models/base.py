from collections import Counter
from typing import Any, Iterable, Optional, override
from uuid import uuid4

from django.db import models, transaction
from django.db.models import ForeignObjectRel, Manager, Model, ProtectedError, fields
from django.db.models.base import ModelBase
from django.utils.translation import gettext_lazy

from porsche.core.django.db.manager import PorscheManager
from porsche.models.constants import UID
from porsche.utils.text import camel_case_to_snake_case


class PorscheModelBase(ModelBase):
    def __new__(cls, name, bases, namespace, **kwargs):
        if "Meta" in namespace:
            Meta = namespace["Meta"]
        else:

            class Meta:
                pass

        if not getattr(Meta, "default_related_name", None):
            Meta.default_related_name = camel_case_to_snake_case(name)

        namespace["Meta"] = Meta
        return super().__new__(cls, name, bases, namespace, **kwargs)


class PorscheModel(Model, metaclass=PorscheModelBase):
    objects = PorscheManager()
    _objects = Manager()

    deleted = fields.BooleanField(default=False, verbose_name=gettext_lazy("是否删除"))

    create_time = fields.DateTimeField(auto_now_add=True, verbose_name=gettext_lazy("创建时间"))
    update_time = fields.DateTimeField(auto_now=True, verbose_name=gettext_lazy("更新时间"))

    uid = fields.UUIDField(unique=True, default=uuid4, db_index=True, verbose_name=gettext_lazy("唯一标识"))

    class Meta:
        abstract = True

    def get_related_objects(self):
        related_objects = [
            f for f in self._meta.get_fields() if (f.one_to_many or f.one_to_one) and f.auto_created and not f.concrete
        ]
        return related_objects

    @override
    def delete(
        self,
        using: Any | None = None,
        keep_parents: bool = False,
        soft: bool = True,
    ) -> tuple[int, dict[str, int]]:
        if not soft:
            with transaction.atomic(using=using, savepoint=False):
                return super().delete(using, keep_parents)

        counter = Counter()
        # 任何一层被 PROTECT 拒绝时，整棵级联树一起回滚
        with transaction.atomic(using=using):
            self._soft_delete(using, counter)
        return counter.total(), dict(counter)

    def _soft_delete(self, using: Any | None, counter: Counter) -> None:
        """软删除自身，并按各反向关系的 `on_delete` 处理引用方。"""
        # 先标记自身，使循环引用能够终止
        self.deleted = True
        self.save(update_fields=["deleted"], using=using)
        counter[self._meta.label] += 1

        for relation in self.get_related_objects():
            self._apply_on_delete(relation, using, counter)

    def _apply_on_delete(self, relation: ForeignObjectRel, using: Any | None, counter: Counter) -> None:
        on_delete, field = relation.on_delete, relation.field
        if on_delete is models.DO_NOTHING:
            return

        # 一对一和一对多统一按外键查询
        queryset = relation.related_model._base_manager.db_manager(using).filter(**{field.name: self})
        is_soft_deletable = issubclass(relation.related_model, PorscheModel)
        if is_soft_deletable:
            queryset = queryset.filter(deleted=False)
        related_objects = list(queryset)
        if not related_objects:
            return

        if on_delete in (models.PROTECT, models.RESTRICT) or (on_delete is models.CASCADE and not is_soft_deletable):
            raise ProtectedError(
                f"Cannot delete {self._meta.label}: referenced by {relation.related_model._meta.label}.{field.name}",
                set(related_objects),
            )
        if on_delete is models.CASCADE:
            for obj in related_objects:
                obj._soft_delete(using, counter)
            return

        if on_delete is models.SET_NULL:
            value = None
        elif on_delete is models.SET_DEFAULT:
            value = field.get_default()
        else:
            raise NotImplementedError(f"Soft delete does not support the on_delete of {field}")
        for obj in related_objects:
            setattr(obj, field.attname, value)
            obj.save(update_fields=[field.name], using=using)

    @override
    def save(
        self,
        force_insert: bool | tuple[ModelBase, ...] = False,
        force_update: bool = False,
        using: str | None = None,
        update_fields: Iterable[str] | None = None,
    ) -> None:
        if update_fields and "update_time" not in update_fields:
            update_fields = set(update_fields)
            update_fields.add("update_time")

        super().save(
            force_insert=force_insert,
            force_update=force_update,
            using=using,
            update_fields=update_fields,
        )


def get_object[T: PorscheModel | Model](
    model: type[T],
    uid: Optional[UID] = None,
    *,
    raise_exception: bool = False,
    **kwargs,
) -> Optional[T]:
    if uid:
        kwargs.setdefault("uid", uid)
    try:
        instance = model.objects.get(**kwargs)
    except model.DoesNotExist:
        if raise_exception:
            raise
        instance = None
    return instance
