from django.contrib import admin

from .models import MovimentacaoEstoque


@admin.register(MovimentacaoEstoque)
class MovimentacaoEstoqueAdmin(admin.ModelAdmin):
    """Somente consulta: movimentações são criadas pelos services e nunca alteradas."""

    list_display = (
        "realizado_em",
        "produto",
        "tipo",
        "quantidade_unidades",
        "saldo_resultante_unidades",
        "usuario",
        "motivo",
    )
    list_filter = ("tipo", "realizado_em")
    search_fields = ("produto__nome", "produto__codigo_interno", "motivo")
    list_select_related = ("produto", "usuario")
    date_hierarchy = "realizado_em"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
