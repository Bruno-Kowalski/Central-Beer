from datetime import timedelta

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone

# A SEFAZ só aceita o cancelamento da NFC-e até 30 minutos após a autorização.
PRAZO_CANCELAMENTO = timedelta(minutes=30)


class NotaFiscal(models.Model):
    """NFC-e (modelo 65) de uma venda, emitida pela Focus NFe ou em modo simulado.

    Fluxo: a nota é PREPARADA (PENDENTE) na mesma transação da venda e transmitida
    logo depois. Se a transmissão falhar, fica pendente para reenvio. Cada nova
    tentativa troca a `referencia` (o `ref` enviado à Focus); quando o resultado da
    anterior é incerto (timeout ou processamento), ela é consultada antes de emitir
    de novo, para nunca gerar duas notas autorizadas para a mesma venda.
    """

    class Status(models.TextChoices):
        PENDENTE = "PENDENTE", "Pendente"
        PROCESSANDO = "PROCESSANDO", "Processando"
        ERRO_COMUNICACAO = "ERRO_COMUNICACAO", "Falha de comunicação"
        REJEITADA = "REJEITADA", "Rejeitada"
        AUTORIZADA = "AUTORIZADA", "Autorizada"
        CANCELADA = "CANCELADA", "Cancelada"
        DESCARTADA = "DESCARTADA", "Descartada"

    # Ainda não autorizadas: aparecem em "pendentes" e podem ser (re)transmitidas.
    STATUS_PENDENTES = (Status.PENDENTE, Status.PROCESSANDO, Status.ERRO_COMUNICACAO, Status.REJEITADA)

    class Ambiente(models.TextChoices):
        SIMULADO = "SIMULADO", "Simulado (sem valor fiscal)"
        HOMOLOGACAO = "HOMOLOGACAO", "Homologação (sem valor fiscal)"
        PRODUCAO = "PRODUCAO", "Produção"

    id = models.BigAutoField(primary_key=True, db_column="ID")
    venda = models.OneToOneField(
        "vendas.Venda", on_delete=models.PROTECT, related_name="nota_fiscal", verbose_name="venda", db_column="VENDA_ID"
    )
    ambiente = models.CharField("ambiente", max_length=12, choices=Ambiente.choices, db_column="AMBIENTE")
    status = models.CharField(
        "status", max_length=16, choices=Status.choices, default=Status.PENDENTE, db_column="STATUS"
    )
    referencia = models.CharField("referência na Focus", max_length=64, unique=True, db_column="REFERENCIA")
    tentativas = models.PositiveIntegerField("tentativas de envio", default=0, db_column="TENTATIVAS")
    chave = models.CharField("chave de acesso", max_length=44, null=True, blank=True, db_column="CHAVE")
    numero = models.CharField("número", max_length=20, blank=True, default="", db_column="NUMERO")
    serie = models.CharField("série", max_length=5, blank=True, default="", db_column="SERIE")
    mensagem = models.CharField("mensagem da SEFAZ/Focus", max_length=500, blank=True, default="", db_column="MENSAGEM")
    url_danfe = models.CharField("URL do DANFE", max_length=500, blank=True, default="", db_column="URL_DANFE")
    url_qrcode = models.CharField("URL do QR Code", max_length=1000, blank=True, default="", db_column="URL_QRCODE")
    criada_em = models.DateTimeField("preparada em", default=timezone.now, db_column="CRIADA_EM")
    solicitada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="notas_solicitadas",
        verbose_name="último envio por",
        db_column="SOLICITADA_POR_ID",
    )
    solicitada_em = models.DateTimeField("último envio em", null=True, blank=True, db_column="SOLICITADA_EM")
    autorizada_em = models.DateTimeField("autorizada em", null=True, blank=True, db_column="AUTORIZADA_EM")
    cancelada_em = models.DateTimeField("cancelada em", null=True, blank=True, db_column="CANCELADA_EM")
    justificativa_cancelamento = models.CharField(
        "justificativa do cancelamento", max_length=255, blank=True, default="", db_column="JUSTIFICATIVA_CANCELAMENTO"
    )

    class Meta:
        db_table = "TB_NOTA_FISCAL"
        verbose_name = "Nota fiscal"
        verbose_name_plural = "Notas fiscais"
        ordering = ["-criada_em", "-id"]
        indexes = [
            models.Index(fields=["status", "-criada_em"], name="ix_nota_status_data"),
            models.Index(fields=["-criada_em"], name="ix_nota_data"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~Q(status__in=["AUTORIZADA", "CANCELADA"])
                | (Q(chave__isnull=False) & Q(autorizada_em__isnull=False)),
                name="ck_nota_autorizada_tem_chave",
            ),
            models.CheckConstraint(
                condition=(Q(status="CANCELADA") & Q(cancelada_em__isnull=False))
                | (~Q(status="CANCELADA") & Q(cancelada_em__isnull=True)),
                name="ck_nota_cancelamento_coerente",
            ),
            models.CheckConstraint(
                condition=~Q(status="DESCARTADA") | Q(chave__isnull=True),
                name="ck_nota_descartada_sem_chave",
            ),
        ]

    def __str__(self):
        return f"NFC-e da venda #{self.venda_id} ({self.get_status_display()})"

    @property
    def cancelavel_ate(self):
        """Limite para cancelar (só para nota autorizada)."""
        if self.status != self.Status.AUTORIZADA or not self.autorizada_em:
            return None
        return self.autorizada_em + PRAZO_CANCELAMENTO

    @property
    def cancelavel(self):
        limite = self.cancelavel_ate
        return limite is not None and timezone.now() <= limite
