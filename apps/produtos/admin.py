from django.contrib import admin

from .models import Categoria, Produto


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("id", "nome", "ativo")
    list_filter = ("ativo",)
    search_fields = ("nome",)


@admin.register(Produto)
class ProdutoAdmin(admin.ModelAdmin):
    list_display = (
        "codigo_interno",
        "nome",
        "categoria",
        "preco_unitario_centavos",
        "estoque_atual_unidades",
        "estoque_minimo_unidades",
        "ativo",
    )
    list_filter = ("ativo", "categoria")
    search_fields = ("nome", "marca", "codigo_interno", "codigo_barras")
    list_select_related = ("categoria",)
    # O saldo só muda pelas movimentações de estoque e vendas.
    readonly_fields = ("estoque_atual_unidades",)

    def has_delete_permission(self, request, obj=None):
        # Exclusão pelo admin ignoraria a regra de histórico; use a API ou inative.
        return False
