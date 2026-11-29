from django.urls import path

from .views import (
    AjusteEstoqueView,
    EntradaEstoqueView,
    MovimentacaoEstoqueDetailView,
    MovimentacaoEstoqueListView,
    SaldoEstoqueView,
)

urlpatterns = [
    path("estoque/", SaldoEstoqueView.as_view(), name="estoque-saldos"),
    path("estoque/entradas/", EntradaEstoqueView.as_view(), name="estoque-entradas"),
    path("estoque/ajustes/", AjusteEstoqueView.as_view(), name="estoque-ajustes"),
    path("movimentacoes/", MovimentacaoEstoqueListView.as_view(), name="movimentacoes-lista"),
    path("movimentacoes/<int:pk>/", MovimentacaoEstoqueDetailView.as_view(), name="movimentacoes-detalhe"),
]
