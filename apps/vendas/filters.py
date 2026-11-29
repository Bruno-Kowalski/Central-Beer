import django_filters

from .models import Venda


class VendaFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(choices=Venda.Status.choices)
    caixa = django_filters.NumberFilter(field_name="caixa_id", label="ID do caixa")
    atendente = django_filters.NumberFilter(field_name="atendente_id", label="ID do atendente")
    data_inicio = django_filters.DateFilter(
        field_name="realizada_em", lookup_expr="date__gte", label="Realizadas a partir de (AAAA-MM-DD)"
    )
    data_fim = django_filters.DateFilter(
        field_name="realizada_em", lookup_expr="date__lte", label="Realizadas até (AAAA-MM-DD)"
    )

    class Meta:
        model = Venda
        fields = ["status", "caixa", "atendente", "data_inicio", "data_fim"]
