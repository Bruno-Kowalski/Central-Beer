from django.contrib import admin

from .models import Caixa, ConferenciaCaixa, MovimentacaoCaixa


class _SomenteLeitura:
    """Registros de caixa só mudam pelos services (API)."""

    def has_add_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class MovimentacaoInline(_SomenteLeitura, admin.TabularInline):
    model = MovimentacaoCaixa
    extra = 0
    fields = ("realizado_em", "tipo", "valor_centavos", "motivo", "usuario")


class ConferenciaInline(_SomenteLeitura, admin.TabularInline):
    model = ConferenciaCaixa
    extra = 0
    fields = ("forma_pagamento", "valor_esperado_centavos", "valor_conferido_centavos", "diferenca_centavos")


@admin.register(Caixa)
class CaixaAdmin(_SomenteLeitura, admin.ModelAdmin):
    list_display = ("id", "status", "aberto_em", "operador_abertura", "valor_inicial_centavos", "fechado_em")
    list_filter = ("status", "aberto_em")
    list_select_related = ("operador_abertura",)
    date_hierarchy = "aberto_em"
    inlines = [MovimentacaoInline, ConferenciaInline]
