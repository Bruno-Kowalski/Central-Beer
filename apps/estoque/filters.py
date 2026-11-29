import django_filters

from apps.produtos.filters import ProdutoFilter

from .models import MovimentacaoEstoque


class SaldoEstoqueFilter(ProdutoFilter):
    produto = django_filters.NumberFilter(field_name="id", label="ID do produto")

    class Meta(ProdutoFilter.Meta):
        fields = ["produto", "categoria", "ativo"]


class MovimentacaoEstoqueFilter(django_filters.FilterSet):
    produto = django_filters.NumberFilter(field_name="produto_id", label="ID do produto")
    usuario = django_filters.NumberFilter(field_name="usuario_id", label="ID do usuário")
    tipo = django_filters.ChoiceFilter(choices=MovimentacaoEstoque.Tipo.choices, label="Tipo")
    data_inicio = django_filters.DateFilter(
        field_name="realizado_em", lookup_expr="date__gte", label="Data inicial (AAAA-MM-DD), inclusiva"
    )
    data_fim = django_filters.DateFilter(
        field_name="realizado_em", lookup_expr="date__lte", label="Data final (AAAA-MM-DD), inclusiva"
    )

    class Meta:
        model = MovimentacaoEstoque
        fields = ["produto", "usuario", "tipo", "data_inicio", "data_fim"]
