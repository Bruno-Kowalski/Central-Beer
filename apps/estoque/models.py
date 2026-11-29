from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class MovimentacaoEstoque(models.Model):
    """Registro imutável de cada alteração no saldo de um produto."""

    class Tipo(models.TextChoices):
        ENTRADA = "ENTRADA", "Entrada"
        VENDA = "VENDA", "Venda"
        AJUSTE_POSITIVO = "AJUSTE_POSITIVO", "Ajuste positivo"
        AJUSTE_NEGATIVO = "AJUSTE_NEGATIVO", "Ajuste negativo"
        ESTORNO = "ESTORNO", "Estorno"

    TIPOS_QUE_SOMAM = frozenset({Tipo.ENTRADA, Tipo.AJUSTE_POSITIVO, Tipo.ESTORNO})
    TIPOS_QUE_SUBTRAEM = frozenset({Tipo.VENDA, Tipo.AJUSTE_NEGATIVO})
    TIPOS_AJUSTE = frozenset({Tipo.AJUSTE_POSITIVO, Tipo.AJUSTE_NEGATIVO})

    id = models.BigAutoField(primary_key=True, db_column="ID")
    produto = models.ForeignKey(
        "produtos.Produto",
        on_delete=models.PROTECT,
        related_name="movimentacoes_estoque",
        verbose_name="produto",
        db_column="PRODUTO_ID",
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="movimentacoes_estoque",
        verbose_name="usuário",
        db_column="USUARIO_ID",
    )
    # Preenchido nas movimentações de VENDA e ESTORNO.
    venda = models.ForeignKey(
        "vendas.Venda",
        on_delete=models.PROTECT,
        related_name="movimentacoes_estoque",
        null=True,
        blank=True,
        verbose_name="venda",
        db_column="VENDA_ID",
    )
    tipo = models.CharField("tipo", max_length=20, choices=Tipo.choices, db_column="TIPO")
    quantidade_unidades = models.PositiveIntegerField(
        "quantidade (unidades)", db_column="QUANTIDADE_UNIDADES"
    )
    saldo_resultante_unidades = models.PositiveIntegerField(
        "saldo resultante (unidades)", db_column="SALDO_RESULTANTE_UNIDADES"
    )
    motivo = models.CharField("motivo", max_length=255, blank=True, default="", db_column="MOTIVO")
    realizado_em = models.DateTimeField("realizado em", default=timezone.now, db_column="REALIZADO_EM")

    class Meta:
        db_table = "TB_MOVIMENTACAO_ESTOQUE"
        verbose_name = "Movimentação de estoque"
        verbose_name_plural = "Movimentações de estoque"
        ordering = ["-realizado_em", "-id"]
        indexes = [
            models.Index(fields=["produto", "-realizado_em"], name="ix_mov_estoque_produto_data"),
            models.Index(fields=["tipo", "-realizado_em"], name="ix_mov_estoque_tipo_data"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(quantidade_unidades__gt=0), name="ck_mov_estoque_quantidade_positiva"
            ),
            models.CheckConstraint(
                condition=Q(saldo_resultante_unidades__gte=0), name="ck_mov_estoque_saldo_nao_negativo"
            ),
            models.CheckConstraint(
                condition=~Q(tipo__in=["AJUSTE_POSITIVO", "AJUSTE_NEGATIVO"]) | ~Q(motivo=""),
                name="ck_mov_estoque_ajuste_exige_motivo",
            ),
            # Venda e estorno sempre apontam para a venda; os demais tipos nunca.
            models.CheckConstraint(
                condition=(
                    Q(tipo__in=["VENDA", "ESTORNO"], venda__isnull=False)
                    | (~Q(tipo__in=["VENDA", "ESTORNO"]) & Q(venda__isnull=True))
                ),
                name="ck_mov_estoque_venda_coerente",
            ),
        ]

    def __str__(self):
        return f"{self.get_tipo_display()} de {self.quantidade_unidades} un. — {self.produto}"
