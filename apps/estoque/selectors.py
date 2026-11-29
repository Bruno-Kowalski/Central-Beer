"""Consultas de saldos e do histórico de movimentações."""

from apps.produtos.selectors import listar_produtos

from .models import MovimentacaoEstoque


def listar_saldos():
    return listar_produtos()


def listar_movimentacoes():
    return MovimentacaoEstoque.objects.select_related("produto", "usuario")
