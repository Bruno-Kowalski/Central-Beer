"""Consultas agregadas dos relatórios (UC10). Somente leitura."""

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

from apps.caixa import selectors as caixa_selectors
from apps.core.choices import valores_por_forma
from apps.produtos.models import Produto
from apps.vendas.models import ItemVenda, Pagamento, Venda

# ---------------------------------------------------------------------------
# Estoque
# ---------------------------------------------------------------------------


def relatorio_estoque(*, categoria=None, ativo=None, abaixo_minimo=None, busca=""):
    produtos = Produto.objects.select_related("categoria").order_by("categoria__nome", "nome")
    if categoria is not None:
        produtos = produtos.filter(categoria_id=categoria)
    if ativo is not None:
        produtos = produtos.filter(ativo=ativo)
    condicao_minimo = Q(estoque_atual_unidades__lte=F("estoque_minimo_unidades"))
    if abaixo_minimo is True:
        produtos = produtos.filter(condicao_minimo)
    elif abaixo_minimo is False:
        produtos = produtos.exclude(condicao_minimo)
    if busca:
        produtos = produtos.filter(
            Q(nome__icontains=busca) | Q(marca__icontains=busca)
            | Q(codigo_interno__icontains=busca) | Q(codigo_barras__icontains=busca)
        )

    itens = [
        {
            "produto_id": p.id,
            "codigo_interno": p.codigo_interno,
            "codigo_barras": p.codigo_barras,
            "nome": p.nome,
            "categoria": p.categoria.nome,
            "unidades_por_caixa": p.unidades_por_caixa,
            "estoque_atual_unidades": p.estoque_atual_unidades,
            "estoque_minimo_unidades": p.estoque_minimo_unidades,
            "abaixo_do_minimo": p.abaixo_do_minimo,
            "preco_unitario_centavos": p.preco_unitario_centavos,
            "valor_em_estoque_centavos": p.estoque_atual_unidades * p.preco_unitario_centavos,
            "ativo": p.ativo,
        }
        for p in produtos
    ]
    totais = {
        "produtos": len(itens),
        "unidades_em_estoque": sum(i["estoque_atual_unidades"] for i in itens),
        "valor_em_estoque_centavos": sum(i["valor_em_estoque_centavos"] for i in itens),
        "abaixo_do_minimo": sum(1 for i in itens if i["abaixo_do_minimo"]),
    }
    return {"gerado_em": timezone.now(), "totais": totais, "itens": itens}


# ---------------------------------------------------------------------------
# Vendas
# ---------------------------------------------------------------------------


def _vendas_do_periodo(*, data_inicio, data_fim, caixa=None, atendente=None, produto=None):
    vendas = Venda.objects.filter(realizada_em__date__gte=data_inicio, realizada_em__date__lte=data_fim)
    if caixa is not None:
        vendas = vendas.filter(caixa_id=caixa)
    if atendente is not None:
        vendas = vendas.filter(atendente_id=atendente)
    if produto is not None:
        vendas = vendas.filter(itens__produto_id=produto).distinct()
    return vendas


def relatorio_vendas(*, data_inicio, data_fim, caixa=None, atendente=None, produto=None, status=None):
    base = _vendas_do_periodo(
        data_inicio=data_inicio, data_fim=data_fim, caixa=caixa, atendente=atendente, produto=produto
    )
    finalizadas = base.filter(status=Venda.Status.FINALIZADA)
    canceladas = base.filter(status=Venda.Status.CANCELADA)

    soma_finalizadas = finalizadas.aggregate(
        quantidade=Count("id"),
        total=Sum("total_centavos"),
        descontos=Sum("desconto_centavos"),
        com_desconto=Count("id", filter=Q(desconto_centavos__gt=0)),
    )
    soma_canceladas = canceladas.aggregate(quantidade=Count("id"), total=Sum("total_centavos"))
    quantidade = soma_finalizadas["quantidade"]
    total = soma_finalizadas["total"] or 0

    por_forma = valores_por_forma()
    for linha in (
        Pagamento.objects.filter(venda__in=finalizadas).values("forma").annotate(total=Sum("valor_aplicado_centavos"))
    ):
        por_forma[linha["forma"]] = linha["total"] or 0

    itens = ItemVenda.objects.filter(venda__in=finalizadas)
    if produto is not None:
        itens = itens.filter(produto_id=produto)
    por_produto = [
        {
            "produto_id": linha["produto_id"],
            "codigo_interno": linha["produto__codigo_interno"],
            "nome": linha["produto__nome"],
            "unidades_vendidas": linha["unidades"],
            "total_centavos": linha["total"],
        }
        for linha in itens.values("produto_id", "produto__codigo_interno", "produto__nome")
        .annotate(unidades=Sum("quantidade_unidades_baixadas"), total=Sum("subtotal_centavos"))
        .order_by("-total", "produto__nome")
    ]

    por_dia = [
        {"data": linha["dia"], "quantidade": linha["quantidade"], "total_centavos": linha["total"]}
        for linha in finalizadas.annotate(dia=TruncDate("realizada_em", tzinfo=timezone.get_current_timezone()))
        .values("dia")
        .annotate(quantidade=Count("id"), total=Sum("total_centavos"))
        .order_by("dia")
    ]

    listagem = base if status is None else base.filter(status=status)
    vendas = [
        {
            "id": v.id,
            "realizada_em": v.realizada_em,
            "caixa": v.caixa_id,
            "atendente": v.atendente.nome,
            "status": v.status,
            "total_centavos": v.total_centavos,
            "formas_pagamento": sorted({p.forma for p in v.pagamentos.all()}),
            "cancelada_em": v.cancelada_em,
            "motivo_cancelamento": v.motivo_cancelamento,
        }
        for v in listagem.select_related("atendente").prefetch_related("pagamentos").order_by("realizada_em", "id")
    ]

    return {
        "periodo": {"data_inicio": data_inicio, "data_fim": data_fim},
        "gerado_em": timezone.now(),
        "totais": {
            "vendas_finalizadas": quantidade,
            "total_centavos": total,
            "ticket_medio_centavos": total // quantidade if quantidade else 0,
            "vendas_canceladas": soma_canceladas["quantidade"],
            "canceladas_total_centavos": soma_canceladas["total"] or 0,
            "vendas_com_desconto": soma_finalizadas["com_desconto"],
            "descontos_centavos": soma_finalizadas["descontos"] or 0,
        },
        "por_forma": por_forma,
        "por_produto": por_produto,
        "por_dia": por_dia,
        "vendas": vendas,
    }


# ---------------------------------------------------------------------------
# Fechamento de caixa
# ---------------------------------------------------------------------------


def relatorio_fechamento(caixa):
    resumo = caixa_selectors.resumo_caixa(caixa)
    conferencias = {c.forma_pagamento: c for c in caixa.conferencias.all()}
    formas = [
        {
            "forma_pagamento": forma,
            "vendas_centavos": resumo.vendas.por_forma[forma],
            "esperado_centavos": resumo.esperado_por_forma[forma],
            "conferido_centavos": conferencias[forma].valor_conferido_centavos if forma in conferencias else None,
            "diferenca_centavos": conferencias[forma].diferenca_centavos if forma in conferencias else None,
        }
        for forma in resumo.esperado_por_forma
    ]
    diferencas = [f["diferenca_centavos"] for f in formas if f["diferenca_centavos"] is not None]
    return {
        "resumo": resumo,
        "formas": formas,
        "diferenca_total_centavos": sum(diferencas) if diferencas else None,
        "movimentacoes": list(caixa.movimentacoes.select_related("usuario").order_by("realizado_em", "id")),
        "gerado_em": timezone.now(),
    }
