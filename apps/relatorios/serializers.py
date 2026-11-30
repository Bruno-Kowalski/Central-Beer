from django.utils import timezone
from rest_framework import serializers

from apps.caixa.serializers import MovimentacaoCaixaSerializer, ResumoCaixaSerializer, ValoresPorFormaSerializer
from apps.core.choices import FormaPagamento
from apps.vendas.models import Venda

MAX_DIAS_PERIODO = 366

FORMATOS = [("json", "JSON"), ("csv", "CSV")]


# --- Filtros (query string) -------------------------------------------------


class _FormatoSerializer(serializers.Serializer):
    formato = serializers.ChoiceField(choices=FORMATOS, default="json", help_text="json (padrão) ou csv.")


class FiltroEstoqueSerializer(_FormatoSerializer):
    categoria = serializers.IntegerField(required=False, min_value=1)
    ativo = serializers.BooleanField(required=False, allow_null=True, default=None)
    abaixo_minimo = serializers.BooleanField(required=False, allow_null=True, default=None)
    busca = serializers.CharField(required=False, allow_blank=True, default="")


class FiltroVendasSerializer(_FormatoSerializer):
    data_inicio = serializers.DateField(required=False, help_text="AAAA-MM-DD. Padrão: hoje.")
    data_fim = serializers.DateField(required=False, help_text="AAAA-MM-DD. Padrão: igual à data inicial.")
    caixa = serializers.IntegerField(required=False, min_value=1)
    atendente = serializers.IntegerField(required=False, min_value=1)
    produto = serializers.IntegerField(required=False, min_value=1)
    status = serializers.ChoiceField(
        choices=Venda.Status.choices, required=False,
        help_text="Filtra só a listagem de vendas; os totais sempre separam finalizadas e canceladas.",
    )

    def validate(self, dados):
        hoje = timezone.localdate()
        dados["data_inicio"] = dados.get("data_inicio") or dados.get("data_fim") or hoje
        dados["data_fim"] = dados.get("data_fim") or dados["data_inicio"]
        if dados["data_inicio"] > dados["data_fim"]:
            raise serializers.ValidationError({"data_fim": ["A data final não pode ser anterior à data inicial."]})
        if (dados["data_fim"] - dados["data_inicio"]).days >= MAX_DIAS_PERIODO:
            raise serializers.ValidationError({"data_fim": [f"O período máximo é de {MAX_DIAS_PERIODO} dias."]})
        return dados


class FiltroFechamentoSerializer(_FormatoSerializer):
    pass


# --- Saída: estoque ----------------------------------------------------------


class _ItemEstoqueSerializer(serializers.Serializer):
    produto_id = serializers.IntegerField()
    codigo_interno = serializers.CharField()
    codigo_barras = serializers.CharField(allow_null=True)
    nome = serializers.CharField()
    categoria = serializers.CharField()
    unidades_por_caixa = serializers.IntegerField()
    estoque_atual_unidades = serializers.IntegerField()
    estoque_minimo_unidades = serializers.IntegerField()
    abaixo_do_minimo = serializers.BooleanField()
    preco_unitario_centavos = serializers.IntegerField()
    valor_em_estoque_centavos = serializers.IntegerField(help_text="Estoque atual × preço unitário.")
    ativo = serializers.BooleanField()


class _TotaisEstoqueSerializer(serializers.Serializer):
    produtos = serializers.IntegerField()
    unidades_em_estoque = serializers.IntegerField()
    valor_em_estoque_centavos = serializers.IntegerField()
    abaixo_do_minimo = serializers.IntegerField()


class RelatorioEstoqueSerializer(serializers.Serializer):
    gerado_em = serializers.DateTimeField()
    mensagem = serializers.CharField(allow_null=True, help_text="Preenchida quando nenhum registro atende aos filtros.")
    totais = _TotaisEstoqueSerializer()
    itens = _ItemEstoqueSerializer(many=True)


# --- Saída: vendas -----------------------------------------------------------


class _PeriodoSerializer(serializers.Serializer):
    data_inicio = serializers.DateField()
    data_fim = serializers.DateField()


class _TotaisVendasSerializer(serializers.Serializer):
    vendas_finalizadas = serializers.IntegerField()
    total_centavos = serializers.IntegerField()
    ticket_medio_centavos = serializers.IntegerField()
    vendas_canceladas = serializers.IntegerField()
    canceladas_total_centavos = serializers.IntegerField()
    vendas_com_desconto = serializers.IntegerField(help_text="Finalizadas com desconto autorizado.")
    descontos_centavos = serializers.IntegerField(help_text="Soma dos descontos das vendas finalizadas.")


class _VendaPorProdutoSerializer(serializers.Serializer):
    produto_id = serializers.IntegerField()
    codigo_interno = serializers.CharField()
    nome = serializers.CharField()
    unidades_vendidas = serializers.IntegerField()
    total_centavos = serializers.IntegerField()


class _VendaPorDiaSerializer(serializers.Serializer):
    data = serializers.DateField()
    quantidade = serializers.IntegerField()
    total_centavos = serializers.IntegerField()


class _VendaListadaSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    realizada_em = serializers.DateTimeField()
    caixa = serializers.IntegerField()
    atendente = serializers.CharField()
    status = serializers.ChoiceField(choices=Venda.Status.choices)
    total_centavos = serializers.IntegerField()
    formas_pagamento = serializers.ListField(child=serializers.ChoiceField(choices=FormaPagamento.choices))
    cancelada_em = serializers.DateTimeField(allow_null=True)
    motivo_cancelamento = serializers.CharField(allow_null=True)


class RelatorioVendasSerializer(serializers.Serializer):
    periodo = _PeriodoSerializer()
    gerado_em = serializers.DateTimeField()
    mensagem = serializers.CharField(allow_null=True)
    totais = _TotaisVendasSerializer()
    por_forma = ValoresPorFormaSerializer(help_text="Somente vendas finalizadas (dinheiro já líquido do troco).")
    por_produto = _VendaPorProdutoSerializer(many=True)
    por_dia = _VendaPorDiaSerializer(many=True)
    vendas = _VendaListadaSerializer(many=True)


# --- Saída: fechamento de caixa -----------------------------------------------


class _FormaFechamentoSerializer(serializers.Serializer):
    forma_pagamento = serializers.ChoiceField(choices=FormaPagamento.choices)
    vendas_centavos = serializers.IntegerField()
    esperado_centavos = serializers.IntegerField()
    conferido_centavos = serializers.IntegerField(allow_null=True, help_text="Nulo enquanto o caixa está aberto.")
    diferenca_centavos = serializers.IntegerField(allow_null=True, help_text="Conferido − esperado (negativo = falta).")


class RelatorioFechamentoSerializer(serializers.Serializer):
    gerado_em = serializers.DateTimeField()
    resumo = ResumoCaixaSerializer()
    formas = _FormaFechamentoSerializer(many=True)
    diferenca_total_centavos = serializers.IntegerField(allow_null=True)
    movimentacoes = MovimentacaoCaixaSerializer(many=True)
