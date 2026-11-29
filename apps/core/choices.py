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
