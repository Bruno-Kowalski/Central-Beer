import django_filters
from django.db.models import F, Q

from .models import Categoria, Produto


class CategoriaFilter(django_filters.FilterSet):
    busca = django_filters.CharFilter(
        field_name="nome", lookup_expr="icontains", label="Busca por nome"
    )

    class Meta:
        model = Categoria
        fields = ["ativo"]


class ProdutoFilter(django_filters.FilterSet):
    busca = django_filters.CharFilter(
        method="filtrar_busca",
        label="Busca por nome, marca, código interno ou código de barras",
    )
    abaixo_minimo = django_filters.BooleanFilter(
        method="filtrar_abaixo_minimo",
        label="Somente produtos com estoque atual menor ou igual ao mínimo",
    )

    class Meta:
        model = Produto
        fields = ["categoria", "ativo"]

    def filtrar_busca(self, queryset, name, valor):
        valor = valor.strip()
        if not valor:
            return queryset
        return queryset.filter(
            Q(nome__icontains=valor)
            | Q(marca__icontains=valor)
            | Q(codigo_interno__icontains=valor)
            | Q(codigo_barras__icontains=valor)
        )

    def filtrar_abaixo_minimo(self, queryset, name, valor):
        condicao = Q(estoque_atual_unidades__lte=F("estoque_minimo_unidades"))
        return queryset.filter(condicao) if valor else queryset.exclude(condicao)
