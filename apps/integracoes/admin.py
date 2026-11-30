from django.contrib import admin

from .models import NotaFiscal


@admin.register(NotaFiscal)
class NotaFiscalAdmin(admin.ModelAdmin):
    """Somente consulta: a nota só muda pelos services (emissão e cancelamento)."""

    list_display = ["venda", "status", "ambiente", "numero", "autorizada_em", "cancelada_em"]
    list_filter = ["status", "ambiente"]
    search_fields = ["chave", "referencia", "venda__id"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
