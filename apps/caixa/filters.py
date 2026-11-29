import django_filters

from .models import Caixa


class CaixaFilter(django_filters.FilterSet):
    status = django_filters.ChoiceFilter(choices=Caixa.Status.choices)
    operador = django_filters.NumberFilter(field_name="operador_abertura_id", label="ID do operador da abertura")
    data_inicio = django_filters.DateFilter(
        field_name="aberto_em", lookup_expr="date__gte", label="Abertos a partir de (AAAA-MM-DD)"
    )
    data_fim = django_filters.DateFilter(
        field_name="aberto_em", lookup_expr="date__lte", label="Abertos até (AAAA-MM-DD)"
    )

    class Meta:
        model = Caixa
        fields = ["status", "operador", "data_inicio", "data_fim"]
