from porsche.api.filters.company import CompanyFilter
from porsche.api.serializers.company import (
    CompanyCreateSerializer,
    CompanyListSerializer,
    CompanyRetrieveSerializer,
    CompanyUpdateSerializer,
)
from porsche.core.restframework import PorscheModelViewSet
from porsche.core.restframework.permissions import IsAdminOrReadOnly
from porsche.models import Company


class CompanyViewSet(PorscheModelViewSet):
    queryset = Company.objects.all()
    permission_classes = (IsAdminOrReadOnly,)
    list_serializer_class = CompanyListSerializer
    retrieve_serializer_class = CompanyRetrieveSerializer
    create_serializer_class = CompanyCreateSerializer
    update_serializer_class = CompanyUpdateSerializer

    search_fields = ("name",)
    ordering = ("name",)

    filterset_class = CompanyFilter
