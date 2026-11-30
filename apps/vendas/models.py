from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from apps.core.choices import FormaPagamento, ModoQuantidade


class Venda(models.Model):
    """Venda registrada no PDV. Nunca é apagada: o cancelamento muda o status
    e gera estorno no estoque."""

    class Status(models.TextChoices):
        FINALIZADA = "FINALIZADA", "Finalizada"
        CANCELADA = "CANCELADA", "Cancelada"

    id = models.BigAutoField(primary_key=True, db_column="ID")
    caixa = models.ForeignKey(
        "caixa.Caixa", on_delete=models.PROTECT, related_name="vendas", verbose_name="caixa", db_column="CAIXA_ID"
    )
    atendente = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="vendas",
        verbose_name="atendente",
        db_column="ATENDENTE_ID",
    )
    # Gerado pelo front a cada tentativa de finalização: repetir o envio não duplica a venda.
    operacao_uid = models.CharField("UID da operação", max_length=64, unique=True, db_column="OPERACAO_UID")
    realizada_em = models.DateTimeField("realizada em", default=timezone.now, db_column="REALIZADA_EM")
    status = models.CharField(
        "status", max_length=10, choices=Status.choices, default=Status.FINALIZADA, db_column="STATUS"
    )
    # subtotal = soma dos itens; total = subtotal − desconto (o que o cliente paga).
    subtotal_centavos = models.PositiveIntegerField("subtotal (centavos)", default=0, db_column="SUBTOTAL_CENTAVOS")
    desconto_centavos = models.PositiveIntegerField("desconto (centavos)", default=0, db_column="DESCONTO_CENTAVOS")
    autorizador_desconto = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="descontos_autorizados",
        null=True,
        blank=True,
        verbose_name="autorizador do desconto",
        db_column="AUTORIZADOR_DESCONTO_ID",
    )
    motivo_desconto = models.CharField(
        "motivo do desconto", max_length=255, null=True, blank=True, db_column="MOTIVO_DESCONTO"
    )
    total_centavos = models.PositiveIntegerField("total (centavos)", db_column="TOTAL_CENTAVOS")
    cancelada_em = models.DateTimeField("cancelada em", null=True, blank=True, db_column="CANCELADA_EM")
    autorizador_cancelamento = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="cancelamentos_autorizados",
        null=True,
        blank=True,
        verbose_name="autorizador do cancelamento",
        db_column="AUTORIZADOR_CANCELAMENTO_ID",
    )
    motivo_cancelamento = models.CharField(
        "motivo do cancelamento", max_length=255, null=True, blank=True, db_column="MOTIVO_CANCELAMENTO"
    )

    class Meta:
        db_table = "TB_VENDA"
        verbose_name = "Venda"
        verbose_name_plural = "Vendas"
        ordering = ["-realizada_em", "-id"]
        indexes = [
            models.Index(fields=["caixa", "status"], name="ix_venda_caixa_status"),
            models.Index(fields=["-realizada_em"], name="ix_venda_data"),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(total_centavos__gt=0), name="ck_venda_total_positivo"),
            models.CheckConstraint(
                condition=Q(total_centavos=F("subtotal_centavos") - F("desconto_centavos")),
                name="ck_venda_total_igual_subtotal_menos_desconto",
            ),
            models.CheckConstraint(
                condition=Q(desconto_centavos=0, autorizador_desconto__isnull=True, motivo_desconto__isnull=True)
                | (
                    Q(desconto_centavos__gt=0, autorizador_desconto__isnull=False, motivo_desconto__isnull=False)
                    & ~Q(motivo_desconto="")
                ),
                name="ck_venda_desconto_autorizado",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        status="FINALIZADA",
                        cancelada_em__isnull=True,
                        autorizador_cancelamento__isnull=True,
                        motivo_cancelamento__isnull=True,
                    )
                    | (
                        Q(
                            status="CANCELADA",
                            cancelada_em__isnull=False,
                            autorizador_cancelamento__isnull=False,
                            motivo_cancelamento__isnull=False,
                        )
                        & ~Q(motivo_cancelamento="")
                    )
                ),
                name="ck_venda_dados_cancelamento_coerentes",
            ),
        ]

    def __str__(self):
        return f"Venda #{self.pk} ({self.get_status_display()})"

    @property
    def troco_centavos(self):
        return sum(p.troco_centavos for p in self.pagamentos.all())


class ItemVenda(models.Model):
    """Item vendido, com o preço e o fator de conversão congelados (snapshot)."""

    id = models.BigAutoField(primary_key=True, db_column="ID")
    venda = models.ForeignKey(
        Venda, on_delete=models.CASCADE, related_name="itens", verbose_name="venda", db_column="VENDA_ID"
    )
    produto = models.ForeignKey(
        "produtos.Produto",
        on_delete=models.PROTECT,
        related_name="itens_venda",
        verbose_name="produto",
        db_column="PRODUTO_ID",
    )
    modo_venda = models.CharField(
        "modo de venda", max_length=10, choices=ModoQuantidade.choices, db_column="MODO_VENDA"
    )
    quantidade = models.PositiveIntegerField("quantidade", db_column="QUANTIDADE")
    unidades_por_caixa_snapshot = models.PositiveIntegerField(
        "unidades por caixa (na venda)", db_column="UNIDADES_POR_CAIXA_SNAPSHOT"
    )
    quantidade_unidades_baixadas = models.PositiveIntegerField(
        "unidades baixadas do estoque", db_column="QUANTIDADE_UNIDADES_BAIXADAS"
    )
    preco_unitario_centavos_snapshot = models.PositiveIntegerField(
        "preço unitário na venda (centavos)", db_column="PRECO_UNITARIO_CENTAVOS_SNAPSHOT"
    )
    subtotal_centavos = models.PositiveIntegerField("subtotal (centavos)", db_column="SUBTOTAL_CENTAVOS")

    class Meta:
        db_table = "TB_ITEM_VENDA"
        verbose_name = "Item de venda"
        verbose_name_plural = "Itens de venda"
        ordering = ["venda", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(quantidade__gt=0), name="ck_item_venda_quantidade_positiva"),
            models.CheckConstraint(
                condition=Q(unidades_por_caixa_snapshot__gt=0), name="ck_item_venda_fator_positivo"
            ),
            # baixadas = quantidade × (fator se CAIXA, senão 1)
            models.CheckConstraint(
                condition=(
                    Q(modo_venda="UNIDADE", quantidade_unidades_baixadas=F("quantidade"))
                    | Q(
                        modo_venda="CAIXA",
                        quantidade_unidades_baixadas=F("quantidade") * F("unidades_por_caixa_snapshot"),
                    )
                ),
                name="ck_item_venda_unidades_baixadas",
            ),
            # subtotal = baixadas × preço unitário
            models.CheckConstraint(
                condition=Q(
                    subtotal_centavos=F("quantidade_unidades_baixadas") * F("preco_unitario_centavos_snapshot")
                ),
                name="ck_item_venda_subtotal",
            ),
        ]

    def __str__(self):
        return f"{self.quantidade} {self.get_modo_venda_display().lower()}(s) de {self.produto}"


class Pagamento(models.Model):
    """Parte do pagamento de uma venda. Uma venda pode ter vários pagamentos,
    inclusive repetindo a forma (ex.: dois cartões de crédito)."""

    id = models.BigAutoField(primary_key=True, db_column="ID")
    venda = models.ForeignKey(
        Venda, on_delete=models.CASCADE, related_name="pagamentos", verbose_name="venda", db_column="VENDA_ID"
    )
    forma = models.CharField("forma", max_length=10, choices=FormaPagamento.choices, db_column="FORMA")
    # Parte do total quitada por esta forma (em dinheiro, já líquida do troco).
    valor_aplicado_centavos = models.PositiveIntegerField(
        "valor aplicado (centavos)", db_column="VALOR_APLICADO_CENTAVOS"
    )
    # Somente DINHEIRO: quanto o cliente entregou.
    valor_recebido_centavos = models.PositiveIntegerField(
        "valor recebido (centavos)", null=True, blank=True, db_column="VALOR_RECEBIDO_CENTAVOS"
    )
    troco_centavos = models.PositiveIntegerField("troco (centavos)", default=0, db_column="TROCO_CENTAVOS")

    class Meta:
        db_table = "TB_PAGAMENTO"
        verbose_name = "Pagamento"
        verbose_name_plural = "Pagamentos"
        ordering = ["venda", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(valor_aplicado_centavos__gt=0), name="ck_pagamento_valor_positivo"),
            models.CheckConstraint(
                condition=(
                    Q(
                        forma="DINHEIRO",
                        valor_recebido_centavos__isnull=False,
                        valor_recebido_centavos__gte=F("valor_aplicado_centavos"),
                        troco_centavos=F("valor_recebido_centavos") - F("valor_aplicado_centavos"),
                    )
                    | (~Q(forma="DINHEIRO") & Q(valor_recebido_centavos__isnull=True, troco_centavos=0))
                ),
                name="ck_pagamento_troco_somente_dinheiro",
            ),
        ]

    def __str__(self):
        return f"{self.get_forma_display()}: {self.valor_aplicado_centavos} centavos"
