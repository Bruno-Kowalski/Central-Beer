"""Consultas de vendas."""

from django.db.models import Prefetch

from .models import ItemVenda, Venda


def listar_vendas():
    return Venda.objects.select_related("atendente", "autorizador_cancelamento").prefetch_related("pagamentos")


def detalhar_vendas():
    return listar_vendas().prefetch_related(
        Prefetch("itens", queryset=ItemVenda.objects.select_related("produto"))
    )
