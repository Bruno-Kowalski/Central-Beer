"""Regras de negócio do caixa: abertura, retirada/reforço e fechamento com conferência."""

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.core.choices import FormaPagamento
from apps.core.exceptions import ConflitoError, RegraNegocioError

from . import selectors
from .models import Caixa, ConferenciaCaixa, MovimentacaoCaixa


def bloquear_caixa(caixa_id):
    """Carrega o caixa com lock de linha (SELECT ... FOR UPDATE)."""
    try:
        return Caixa.objects.select_for_update().get(pk=caixa_id)
    except Caixa.DoesNotExist:
        raise RegraNegocioError("Caixa não encontrado.", codigo="caixa_nao_encontrado") from None


def bloquear_caixa_aberto():
    """O caixa aberto, bloqueado para alteração. Usado também pelas vendas."""
    caixa = Caixa.objects.select_for_update().filter(status=Caixa.Status.ABERTO).first()
    if caixa is None:
        raise RegraNegocioError(
            "Nenhum caixa aberto. Abra o caixa antes de registrar vendas.", codigo="caixa_nao_aberto"
        )
    return caixa


def _exigir_aberto(caixa):
    if not caixa.aberto:
        raise ConflitoError("Este caixa já está fechado.", codigo="caixa_fechado")


def abrir_caixa(*, usuario, valor_inicial_centavos):
    """Abre o caixa da loja. Só pode haver um caixa aberto por vez."""
    if valor_inicial_centavos < 0:
        raise RegraNegocioError(
            "O valor inicial não pode ser negativo.",
            codigo="valor_invalido",
            erros={"valor_inicial_centavos": ["O valor inicial não pode ser negativo."]},
        )
    erro_aberto = ConflitoError(
        "Já existe um caixa aberto. Feche-o antes de abrir outro.", codigo="caixa_ja_aberto"
    )
    if Caixa.objects.filter(status=Caixa.Status.ABERTO).exists():
        raise erro_aberto
    try:
        with transaction.atomic():
            return Caixa.objects.create(
                operador_abertura=usuario,
                valor_inicial_centavos=valor_inicial_centavos,
                status=Caixa.Status.ABERTO,
                aberto_em=timezone.now(),
            )
    except IntegrityError as exc:  # duas aberturas simultâneas: o índice único barra a segunda
        raise erro_aberto from exc


@transaction.atomic
def registrar_movimentacao(*, caixa_id, usuario, tipo, valor_centavos, motivo):
    """Retirada (sangria) ou reforço de dinheiro. A retirada não pode deixar o
    dinheiro esperado em caixa negativo."""
    motivo = (motivo or "").strip()
    if not motivo:
        raise RegraNegocioError(
            "O motivo é obrigatório.", codigo="motivo_obrigatorio", erros={"motivo": ["Informe o motivo."]}
        )
    if valor_centavos <= 0:
        raise RegraNegocioError(
            "O valor deve ser maior que zero.",
            codigo="valor_invalido",
            erros={"valor_centavos": ["O valor deve ser maior que zero."]},
        )

    caixa = bloquear_caixa(caixa_id)
    _exigir_aberto(caixa)

    if tipo == MovimentacaoCaixa.Tipo.RETIRADA:
        disponivel = selectors.resumo_caixa(caixa).dinheiro_esperado_centavos
        if valor_centavos > disponivel:
            raise RegraNegocioError(
                f"Retirada maior que o dinheiro disponível em caixa ({disponivel} centavos).",
                codigo="dinheiro_insuficiente",
                erros={"valor_centavos": ["Valor maior que o dinheiro disponível em caixa."]},
            )

    return MovimentacaoCaixa.objects.create(
        caixa=caixa,
        usuario=usuario,
        tipo=tipo,
        valor_centavos=valor_centavos,
        motivo=motivo,
        realizado_em=timezone.now(),
    )


@transaction.atomic
def fechar_caixa(*, caixa_id, usuario, conferidos):
    """Fecha o caixa gravando, para cada forma de pagamento, o valor esperado,
    o conferido e a diferença (conferido − esperado).

    `conferidos`: {forma: valor_conferido_centavos}. Forma não informada conta
    como conferido 0.
    """
    formas_validas = set(FormaPagamento.values)
    invalidas = set(conferidos) - formas_validas
    if invalidas:
        raise RegraNegocioError(
            "Forma de pagamento inválida na conferência.",
            codigo="forma_pagamento_invalida",
            erros={"conferencias": [f"Forma inválida: {forma}." for forma in sorted(invalidas)]},
        )
    if any(valor < 0 for valor in conferidos.values()):
        raise RegraNegocioError(
            "Valores conferidos não podem ser negativos.",
            codigo="valor_invalido",
            erros={"conferencias": ["Valores conferidos não podem ser negativos."]},
        )

    caixa = bloquear_caixa(caixa_id)
    _exigir_aberto(caixa)

    resumo = selectors.resumo_caixa(caixa)
    ConferenciaCaixa.objects.bulk_create(
        [
            ConferenciaCaixa(
                caixa=caixa,
                forma_pagamento=forma,
                valor_esperado_centavos=resumo.esperado_por_forma[forma],
                valor_conferido_centavos=conferidos.get(forma, 0),
                diferenca_centavos=conferidos.get(forma, 0) - resumo.esperado_por_forma[forma],
            )
            for forma in FormaPagamento.values
        ]
    )

    caixa.status = Caixa.Status.FECHADO
    caixa.operador_fechamento = usuario
    caixa.fechado_em = timezone.now()
    caixa.save(update_fields=["status", "operador_fechamento", "fechado_em"])
    return caixa
