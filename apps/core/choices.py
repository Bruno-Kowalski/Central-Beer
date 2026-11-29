"""Escolhas compartilhadas entre apps de domínio."""

from django.db import models


class ModoQuantidade(models.TextChoices):
    """Como a quantidade foi informada: unidades avulsas ou caixas fechadas."""

    UNIDADE = "UNIDADE", "Unidade"
    CAIXA = "CAIXA", "Caixa"


def converter_para_unidades(quantidade, modo, unidades_por_caixa):
    """Converte a quantidade informada para unidades (estoque é sempre em unidades)."""
    fator = unidades_por_caixa if modo == ModoQuantidade.CAIXA else 1
    return quantidade * fator


class FormaPagamento(models.TextChoices):
    """Formas de pagamento aceitas (vendas e conferência de caixa)."""

    DINHEIRO = "DINHEIRO", "Dinheiro"
    PIX = "PIX", "PIX"
    DEBITO = "DEBITO", "Cartão de débito"
    CREDITO = "CREDITO", "Cartão de crédito"


def valores_por_forma(inicial=0):
    """Dicionário {forma: valor} com todas as formas de pagamento, na ordem oficial."""
    return {forma.value: inicial for forma in FormaPagamento}
