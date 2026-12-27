from porsche.api.serializers.user import (
    RoleListSerializer,
    UserCreateSerializer,
    UserListSerializer,
    UserRetrieveSerializer,
    UserUpdateSerializer,
)
from porsche.core.restframework import PorscheGenericViewSet, PorscheListModelMixin, PorscheModelViewSet
from porsche.core.restframework.permissions import IsAdmin, is_admin
from porsche.models import Role, User
from porsche.models.enums import ViewAction


class RoleViewSet(
    PorscheListModelMixin,
    PorscheGenericViewSet,
):
    queryset = Role.objects.all()
    list_serializer_class = RoleListSerializer


class UserViewSet(PorscheModelViewSet):
    queryset = User.objects.all()
    list_serializer_class = UserListSerializer
    retrieve_serializer_class = UserRetrieveSerializer
    create_serializer_class = UserCreateSerializer
    update_serializer_class = UserUpdateSerializer

    search_fields = ["username"]

    def get_permissions(self):
        if self.action in (ViewAction.CREATE, ViewAction.DESTROY):
            return [IsAdmin()]
        return super().get_permissions()

    def get_queryset(self):
        queryset = super().get_queryset()
        # 生成 OpenAPI schema 时没有真实请求
        if getattr(self, "swagger_fake_view", False) or is_admin(self.request.user):
            return queryset
        return queryset.filter(pk=self.request.user.pk)
