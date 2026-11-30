from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower


class Categoria(models.Model):
    id = models.BigAutoField(primary_key=True, db_column="ID")
    nome = models.CharField("nome", max_length=80, db_column="NOME")
    ativo = models.BooleanField("ativo", default=True, db_column="ATIVO")

    class Meta:
        db_table = "TB_CATEGORIA"
        verbose_name = "Categoria"
        verbose_name_plural = "Categorias"
        ordering = ["nome"]
        constraints = [
            # Nome único sem diferenciar maiúsculas/minúsculas ("Cervejas" == "cervejas").
            models.UniqueConstraint(Lower("nome"), name="uq_categoria_nome_ci"),
        ]

    def __str__(self):
        return self.nome


class ProdutoQuerySet(models.QuerySet):
    def abaixo_do_minimo(self):
        return self.filter(estoque_atual_unidades__lte=F("estoque_minimo_unidades"))

    def ativos(self):
        return self.filter(ativo=True)


class Produto(models.Model):
    id = models.BigAutoField(primary_key=True, db_column="ID")
    categoria = models.ForeignKey(
        Categoria,
        on_delete=models.PROTECT,
        related_name="produtos",
        verbose_name="categoria",
        db_column="CATEGORIA_ID",
    )
    codigo_interno = models.CharField(
        "código interno", max_length=40, unique=True, db_column="CODIGO_INTERNO"
    )
    # Opcional, mas único quando informado: vazio é gravado como NULL.
    codigo_barras = models.CharField(
        "código de barras",
        max_length=32,
        unique=True,
        null=True,
        blank=True,
        db_column="CODIGO_BARRAS",
    )
    nome = models.CharField("nome", max_length=150, db_column="NOME")
    marca = models.CharField("marca", max_length=100, blank=True, default="", db_column="MARCA")
    apresentacao = models.CharField(
        "apresentação", max_length=100, blank=True, default="", db_column="APRESENTACAO"
    )
    # Nomenclatura Comum do Mercosul (8 dígitos). Opcional no cadastro, obrigatório para emitir NFC-e.
    ncm = models.CharField("NCM", max_length=8, blank=True, default="", db_column="NCM")
    preco_unitario_centavos = models.PositiveIntegerField(
        "preço unitário (centavos)", db_column="PRECO_UNITARIO_CENTAVOS"
    )
    unidades_por_caixa = models.PositiveIntegerField(
        "unidades por caixa", default=1, db_column="UNIDADES_POR_CAIXA"
    )
    # Só é alterado pelos services de estoque e de vendas.
    estoque_atual_unidades = models.PositiveIntegerField(
        "estoque atual (unidades)", default=0, editable=False, db_column="ESTOQUE_ATUAL_UNIDADES"
    )
    estoque_minimo_unidades = models.PositiveIntegerField(
        "estoque mínimo (unidades)", default=0, db_column="ESTOQUE_MINIMO_UNIDADES"
    )
    ativo = models.BooleanField("ativo", default=True, db_column="ATIVO")

    objects = ProdutoQuerySet.as_manager()

    class Meta:
        db_table = "TB_PRODUTO"
        verbose_name = "Produto"
        verbose_name_plural = "Produtos"
        ordering = ["nome"]
        indexes = [models.Index(fields=["nome"], name="ix_produto_nome")]
        constraints = [
            models.CheckConstraint(
                condition=Q(preco_unitario_centavos__gte=0), name="ck_produto_preco_nao_negativo"
            ),
            models.CheckConstraint(
                condition=Q(unidades_por_caixa__gt=0), name="ck_produto_unidades_por_caixa_positivo"
            ),
            models.CheckConstraint(
                condition=Q(estoque_atual_unidades__gte=0), name="ck_produto_estoque_nao_negativo"
            ),
            models.CheckConstraint(
                condition=Q(estoque_minimo_unidades__gte=0),
                name="ck_produto_estoque_minimo_nao_negativo",
            ),
            models.CheckConstraint(
                condition=Q(ncm="") | Q(ncm__regex=r"^[0-9]{8}$"), name="ck_produto_ncm_8_digitos"
            ),
        ]

    def __str__(self):
        return f"{self.nome} ({self.codigo_interno})"

    @property
    def abaixo_do_minimo(self):
        return self.estoque_atual_unidades <= self.estoque_minimo_unidades
