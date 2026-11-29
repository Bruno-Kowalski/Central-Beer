"""Consultas e cálculos de leitura do caixa (resumo e valores esperados)."""

from dataclasses import dataclass, field

from django.db.models import Count, Sum

from apps.core.choices import FormaPagamento, valores_por_forma

from .models import Caixa, MovimentacaoCaixa


def listar_caixas():
    return Caixa.objects.select_related("operador_abertura", "operador_fechamento")


def caixa_aberto():
    """O caixa aberto no momento, ou None."""
    return listar_caixas().filter(status=Caixa.Status.ABERTO).first()


@dataclass
class TotaisVendas:
    quantidade: int = 0
    total_centavos: int = 0
    por_forma: dict = field(default_factory=valores_por_forma)
    cancelamentos_quantidade: int = 0
    cancelamentos_total_centavos: int = 0


def totais_vendas(caixa):
    """Totais das vendas FINALIZADAS do caixa por forma de pagamento e dos cancelamentos.

    `por_forma` soma o `valor_aplicado_centavos` dos pagamentos (em dinheiro, o
    valor já líquido do troco).
    """
    from apps.vendas.models import Pagamento, Venda  # import local: vendas depende de caixa

    totais = TotaisVendas()
    por_status = (
        Venda.objects.filter(caixa=caixa)
        .values("status")
        .annotate(quantidade=Count("id"), total=Sum("total_centavos"))
    )
    for linha in por_status:
        if linha["status"] == Venda.Status.FINALIZADA:
            totais.quantidade, totais.total_centavos = linha["quantidade"], linha["total"] or 0
        else:
            totais.cancelamentos_quantidade = linha["quantidade"]
            totais.cancelamentos_total_centavos = linha["total"] or 0

    por_forma = (
        Pagamento.objects.filter(venda__caixa=caixa, venda__status=Venda.Status.FINALIZADA)
        .values("forma")
        .annotate(total=Sum("valor_aplicado_centavos"))
    )
    for linha in por_forma:
        totais.por_forma[linha["forma"]] = linha["total"] or 0
    return totais


def _somar_movimentacoes(caixa, tipo):
    total = (
        MovimentacaoCaixa.objects.filter(caixa=caixa, tipo=tipo).aggregate(total=Sum("valor_centavos"))["total"]
    )
    return total or 0


@dataclass
class ResumoCaixa:
    caixa: Caixa
    valor_inicial_centavos: int
    vendas: TotaisVendas
    reforcos_centavos: int
    retiradas_centavos: int
    esperado_por_forma: dict

    @property
    def dinheiro_esperado_centavos(self):
        return self.esperado_por_forma[FormaPagamento.DINHEIRO]


def resumo_caixa(caixa):
    """Resumo do caixa.

    Esperado em DINHEIRO = valor inicial + vendas em dinheiro (já descontado o
    troco) + reforços − retiradas. Demais formas = soma das vendas finalizadas.
    """
    vendas = totais_vendas(caixa)
    reforcos = _somar_movimentacoes(caixa, MovimentacaoCaixa.Tipo.REFORCO)
    retiradas = _somar_movimentacoes(caixa, MovimentacaoCaixa.Tipo.RETIRADA)

    esperado = dict(vendas.por_forma)
    esperado[FormaPagamento.DINHEIRO] = (
        caixa.valor_inicial_centavos + vendas.por_forma[FormaPagamento.DINHEIRO] + reforcos - retiradas
    )
    return ResumoCaixa(
        caixa=caixa,
        valor_inicial_centavos=caixa.valor_inicial_centavos,
        vendas=vendas,
        reforcos_centavos=reforcos,
        retiradas_centavos=retiradas,
        esperado_por_forma=esperado,
    )
