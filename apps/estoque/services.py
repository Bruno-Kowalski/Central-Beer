"""Regras de negócio de estoque.

Único lugar (junto com os services de vendas, que usam `aplicar_movimentacao`)
que altera `Produto.estoque_atual_unidades`. Toda alteração grava uma
MovimentacaoEstoque com usuário, data/hora e saldo resultante.
"""

from django.db import transaction
from django.utils import timezone

from apps.core.choices import ModoQuantidade, converter_para_unidades
from apps.core.exceptions import RegraNegocioError
from apps.produtos.models import Produto

from .models import MovimentacaoEstoque

Tipo = MovimentacaoEstoque.Tipo


def bloquear_produto(produto_id):
    """Carrega o produto com lock de linha (SELECT ... FOR UPDATE)."""
    try:
        return Produto.objects.select_for_update().get(pk=produto_id)
    except Produto.DoesNotExist:
        raise RegraNegocioError(
            "Produto não encontrado.",
            codigo="produto_nao_encontrado",
            erros={"produto_id": ["Produto não encontrado."]},
        ) from None


def aplicar_movimentacao(produto, *, usuario, tipo, quantidade_unidades, motivo="", **extras):
    """Altera o saldo de um produto JÁ BLOQUEADO e registra a movimentação.

    Deve ser chamada dentro de `transaction.atomic()`, com o produto obtido por
    `bloquear_produto` (ou `select_for_update`). Saldo nunca fica negativo.
    """
    if quantidade_unidades <= 0:
        raise RegraNegocioError(
            "A quantidade deve ser maior que zero.",
            codigo="quantidade_invalida",
            erros={"quantidade": ["A quantidade deve ser maior que zero."]},
        )

    if tipo in MovimentacaoEstoque.TIPOS_QUE_SOMAM:
        novo_saldo = produto.estoque_atual_unidades + quantidade_unidades
    elif tipo in MovimentacaoEstoque.TIPOS_QUE_SUBTRAEM:
        novo_saldo = produto.estoque_atual_unidades - quantidade_unidades
    else:  # pragma: no cover - proteção contra tipo novo sem regra
        raise ValueError(f"Tipo de movimentação sem regra de saldo: {tipo}")

    if novo_saldo < 0:
        raise RegraNegocioError(
            f"Estoque insuficiente para {produto.nome}: saldo atual de "
            f"{produto.estoque_atual_unidades} unidade(s), solicitado {quantidade_unidades}.",
            codigo="estoque_insuficiente",
            erros={"quantidade": ["Quantidade maior que o saldo disponível."]},
        )

    produto.estoque_atual_unidades = novo_saldo
    produto.save(update_fields=["estoque_atual_unidades"])

    return MovimentacaoEstoque.objects.create(
        produto=produto,
        usuario=usuario,
        tipo=tipo,
        quantidade_unidades=quantidade_unidades,
        saldo_resultante_unidades=novo_saldo,
        motivo=(motivo or "").strip(),
        realizado_em=timezone.now(),
        **extras,
    )


@transaction.atomic
def registrar_entrada(*, produto_id, usuario, quantidade, modo=ModoQuantidade.UNIDADE, motivo=""):
    """Entrada de mercadoria por unidade ou por caixa (convertida com `unidades_por_caixa`)."""
    produto = bloquear_produto(produto_id)
    if not produto.ativo:
        raise RegraNegocioError(
            "Não é possível dar entrada em produto inativo.",
            codigo="produto_inativo",
            erros={"produto_id": ["Produto inativo."]},
        )
    unidades = converter_para_unidades(quantidade, modo, produto.unidades_por_caixa)
    return aplicar_movimentacao(
        produto,
        usuario=usuario,
        tipo=Tipo.ENTRADA,
        quantidade_unidades=unidades,
        motivo=motivo,
    )


@transaction.atomic
def registrar_ajuste(*, produto_id, usuario, tipo, quantidade_unidades, motivo):
    """Ajuste manual de inventário (positivo ou negativo), sempre com motivo.

    Permitido também em produtos inativos, para corrigir saldo residual.
    """
    if tipo not in MovimentacaoEstoque.TIPOS_AJUSTE:
        raise RegraNegocioError(
            "Tipo de ajuste inválido.", codigo="tipo_ajuste_invalido", erros={"tipo": ["Tipo de ajuste inválido."]}
        )
    if not (motivo or "").strip():
        raise RegraNegocioError(
            "O motivo é obrigatório em ajustes de estoque.",
            codigo="motivo_obrigatorio",
            erros={"motivo": ["Informe o motivo do ajuste."]},
        )
    produto = bloquear_produto(produto_id)
    return aplicar_movimentacao(
        produto,
        usuario=usuario,
        tipo=tipo,
        quantidade_unidades=quantidade_unidades,
        motivo=motivo,
    )
