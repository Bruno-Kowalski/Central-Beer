from django.urls import path

from .views import RelatorioEstoqueView, RelatorioFechamentoView, RelatorioVendasView

urlpatterns = [
    path("relatorios/estoque/", RelatorioEstoqueView.as_view(), name="relatorio-estoque"),
    path("relatorios/vendas/", RelatorioVendasView.as_view(), name="relatorio-vendas"),
    path("relatorios/caixas/<int:pk>/fechamento/", RelatorioFechamentoView.as_view(), name="relatorio-fechamento"),
]
