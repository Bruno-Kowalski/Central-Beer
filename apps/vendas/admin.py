from django.contrib import admin

from .models import ItemVenda, Pagamento, Venda


class _SomenteLeitura:
    """Vendas só são registradas e canceladas pela API (services)."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ItemInline(_SomenteLeitura, admin.TabularInline):
    model = ItemVenda
    extra = 0


class PagamentoInline(_SomenteLeitura, admin.TabularInline):
    model = Pagamento
    extra = 0


@admin.register(Venda)
class VendaAdmin(_SomenteLeitura, admin.ModelAdmin):
    list_display = ("id", "realizada_em", "status", "total_centavos", "atendente", "caixa")
    list_filter = ("status", "realizada_em")
    search_fields = ("operacao_uid",)
    list_select_related = ("atendente",)
    date_hierarchy = "realizada_em"
    inlines = [ItemInline, PagamentoInline]
