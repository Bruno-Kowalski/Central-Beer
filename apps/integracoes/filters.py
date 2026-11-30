import django_filters
from django.db.models import Q

from .models import NotaFiscal

Status = NotaFiscal.Status

# Agrupamentos usados nas abas da tela "Notas fiscais".
SITUACOES = {
    "pendentes": [Status.PENDENTE, Status.PROCESSANDO, Status.ERRO_COMUNICACAO],
    "autorizadas": [Status.AUTORIZADA],
    "canceladas": [Status.CANCELADA],
    "rejeitadas": [Status.REJEITADA],
    "descartadas": [Status.DESCARTADA],
}


class NotaFiscalFilter(django_filters.FilterSet):
    situacao = django_filters.ChoiceFilter(
        choices=[(s, s) for s in SITUACOES],
        method="filtrar_situacao",
        label="pendentes (aguardando envio), autorizadas, canceladas, rejeitadas ou descartadas",
    )
    status = django_filters.ChoiceFilter(choices=Status.choices)
    venda = django_filters.NumberFilter(field_name="venda_id", label="ID da venda")
    data_inicio = django_filters.DateFilter(
        field_name="criada_em", lookup_expr="date__gte", label="Preparadas a partir de (AAAA-MM-DD)"
    )
    data_fim = django_filters.DateFilter(field_name="criada_em", lookup_expr="date__lte", label="Preparadas até (AAAA-MM-DD)")
    busca = django_filters.CharFilter(method="filtrar_busca", label="Número da nota, chave de acesso ou nº da venda (\"#12\" = só a venda 12)")

    class Meta:
        model = NotaFiscal
        fields = ["situacao", "status", "venda", "data_inicio", "data_fim"]

    def filtrar_situacao(self, queryset, name, valor):
        return queryset.filter(status__in=SITUACOES[valor])

    def filtrar_busca(self, queryset, name, valor):
        valor = valor.strip()
        if valor.startswith("#"):  # "#12" = venda 12
            numero_venda = valor[1:].strip()
            return queryset.filter(venda_id=int(numero_venda)) if numero_venda.isdigit() else queryset.none()
        if not valor:
            return queryset
        condicao = Q(numero=valor) | Q(chave__contains=valor.replace(" ", ""))
        if valor.isdigit():
            condicao |= Q(venda_id=int(valor))
        return queryset.filter(condicao)
