from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.core.choices import FormaPagamento


class Caixa(models.Model):
    class Status(models.TextChoices):
        ABERTO = "ABERTO", "Aberto"
        FECHADO = "FECHADO", "Fechado"

    id = models.BigAutoField(primary_key=True, db_column="ID")
    operador_abertura = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="caixas_abertos",
        verbose_name="operador da abertura",
        db_column="OPERADOR_ABERTURA_ID",
    )
    aberto_em = models.DateTimeField("aberto em", default=timezone.now, db_column="ABERTO_EM")
    valor_inicial_centavos = models.PositiveIntegerField(
        "valor inicial (centavos)", db_column="VALOR_INICIAL_CENTAVOS"
    )
    status = models.CharField(
        "status", max_length=10, choices=Status.choices, default=Status.ABERTO, db_column="STATUS"
    )
    operador_fechamento = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="caixas_fechados",
        null=True,
        blank=True,
        verbose_name="operador do fechamento",
        db_column="OPERADOR_FECHAMENTO_ID",
    )
    fechado_em = models.DateTimeField("fechado em", null=True, blank=True, db_column="FECHADO_EM")

    class Meta:
        db_table = "TB_CAIXA"
        verbose_name = "Caixa"
        verbose_name_plural = "Caixas"
        ordering = ["-aberto_em", "-id"]
        constraints = [
            # Regra do escopo: um único caixa aberto por vez na loja.
            models.UniqueConstraint(
                fields=["status"], condition=Q(status="ABERTO"), name="uq_caixa_um_aberto"
            ),
            models.CheckConstraint(
                condition=Q(valor_inicial_centavos__gte=0), name="ck_caixa_valor_inicial_nao_negativo"
            ),
            # Fechado ⇔ tem operador e data de fechamento.
            models.CheckConstraint(
                condition=(
                    Q(status="ABERTO", fechado_em__isnull=True, operador_fechamento__isnull=True)
                    | Q(status="FECHADO", fechado_em__isnull=False, operador_fechamento__isnull=False)
                ),
                name="ck_caixa_dados_fechamento_coerentes",
            ),
        ]

    def __str__(self):
        return f"Caixa #{self.pk} ({self.get_status_display()})"

    @property
    def aberto(self):
        return self.status == self.Status.ABERTO


class MovimentacaoCaixa(models.Model):
    """Retirada (sangria) ou reforço (suprimento) de dinheiro no caixa."""

    class Tipo(models.TextChoices):
        RETIRADA = "RETIRADA", "Retirada"
        REFORCO = "REFORCO", "Reforço"

    id = models.BigAutoField(primary_key=True, db_column="ID")
    caixa = models.ForeignKey(
        Caixa, on_delete=models.PROTECT, related_name="movimentacoes", verbose_name="caixa", db_column="CAIXA_ID"
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="movimentacoes_caixa",
        verbose_name="usuário",
        db_column="USUARIO_ID",
    )
    tipo = models.CharField("tipo", max_length=10, choices=Tipo.choices, db_column="TIPO")
    valor_centavos = models.PositiveIntegerField("valor (centavos)", db_column="VALOR_CENTAVOS")
    motivo = models.CharField("motivo", max_length=255, db_column="MOTIVO")
    realizado_em = models.DateTimeField("realizado em", default=timezone.now, db_column="REALIZADO_EM")

    class Meta:
        db_table = "TB_MOVIMENTACAO_CAIXA"
        verbose_name = "Movimentação de caixa"
        verbose_name_plural = "Movimentações de caixa"
        ordering = ["-realizado_em", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(valor_centavos__gt=0), name="ck_mov_caixa_valor_positivo"),
            models.CheckConstraint(condition=~Q(motivo=""), name="ck_mov_caixa_motivo_obrigatorio"),
        ]

    def __str__(self):
        return f"{self.get_tipo_display()} de {self.valor_centavos} centavos — caixa #{self.caixa_id}"


class ConferenciaCaixa(models.Model):
    """Valor esperado x conferido de cada forma de pagamento no fechamento."""

    id = models.BigAutoField(primary_key=True, db_column="ID")
    caixa = models.ForeignKey(
        Caixa, on_delete=models.PROTECT, related_name="conferencias", verbose_name="caixa", db_column="CAIXA_ID"
    )
    forma_pagamento = models.CharField(
        "forma de pagamento", max_length=10, choices=FormaPagamento.choices, db_column="FORMA_PAGAMENTO"
    )
    valor_esperado_centavos = models.PositiveIntegerField(
        "valor esperado (centavos)", db_column="VALOR_ESPERADO_CENTAVOS"
    )
    valor_conferido_centavos = models.PositiveIntegerField(
        "valor conferido (centavos)", db_column="VALOR_CONFERIDO_CENTAVOS"
    )
    # Conferido − esperado: negativo = falta, positivo = sobra.
    diferenca_centavos = models.IntegerField("diferença (centavos)", db_column="DIFERENCA_CENTAVOS")

    class Meta:
        db_table = "TB_CONFERENCIA_CAIXA"
        verbose_name = "Conferência de caixa"
        verbose_name_plural = "Conferências de caixa"
        ordering = ["caixa", "id"]
        constraints = [
            models.UniqueConstraint(fields=["caixa", "forma_pagamento"], name="uq_conferencia_caixa_forma"),
            models.CheckConstraint(
                condition=Q(diferenca_centavos=F("valor_conferido_centavos") - F("valor_esperado_centavos")),
                name="ck_conferencia_diferenca_calculada",
            ),
        ]

    def __str__(self):
        return f"{self.get_forma_pagamento_display()} — caixa #{self.caixa_id}"
