from rest_framework.permissions import SAFE_METHODS, BasePermission

from porsche.models import Role

__all__ = [
    "IsAdmin",
    "IsAdminOrReadOnly",
    "is_admin",
]


def is_admin(user) -> bool:
    """超级用户，或角色为内置 `admin` 的已认证用户。"""
    if not (user and user.is_authenticated):
        return False
    if user.is_superuser:
        return True
    role = user.role
    return role.category == Role.Category.BUILTIN and role.name == Role.BuiltInName.ADMIN


class IsAdmin(BasePermission):
    def has_permission(self, request, view) -> bool:
        return is_admin(request.user)


class IsAdminOrReadOnly(BasePermission):
    """已认证用户可读，仅管理员可写。"""

    def has_permission(self, request, view) -> bool:
        if not (request.user and request.user.is_authenticated):
            return False
        return request.method in SAFE_METHODS or is_admin(request.user)
