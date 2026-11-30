from rest_framework import serializers

from .models import Categoria, Produto


class CategoriaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = ["id", "nome", "ativo"]
        read_only_fields = ["id"]

    def validate_nome(self, valor):
        if not valor.strip():
            raise serializers.ValidationError("Informe o nome da categoria.")
        return valor


class CategoriaResumoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Categoria
        fields = ["id", "nome"]
        read_only_fields = fields


class ProdutoSerializer(serializers.ModelSerializer):
    """Cadastro de produto. A unicidade dos códigos e a categoria ativa são
    verificadas no service; aqui só o formato dos campos."""

    categoria = serializers.PrimaryKeyRelatedField(
        queryset=Categoria.objects.all(),
        help_text="ID da categoria.",
        error_messages={"does_not_exist": "Categoria não encontrada."},
    )
    categoria_detalhe = CategoriaResumoSerializer(source="categoria", read_only=True)
    codigo_barras = serializers.CharField(
        max_length=32, required=False, allow_blank=True, allow_null=True
    )
    preco_unitario_centavos = serializers.IntegerField(
        min_value=0, help_text="Preço de uma unidade, em centavos (ex.: 4750 = R$ 47,50)."
    )
    ncm = serializers.RegexField(
        r"^\s*(\d{8}|\d{4}\.\d{2}\.\d{2})?\s*$",
        required=False,
        allow_blank=True,
        default="",
        help_text="NCM com 8 dígitos (aceita 2203.00.00). Necessário para emitir NFC-e.",
        error_messages={"invalid": "Informe o NCM com 8 dígitos (ex.: 22030000)."},
    )
    unidades_por_caixa = serializers.IntegerField(min_value=1, required=False, default=1)
    estoque_minimo_unidades = serializers.IntegerField(min_value=0, required=False, default=0)
    estoque_atual_unidades = serializers.IntegerField(
        read_only=True, help_text="Somente leitura: alterado apenas por movimentações de estoque e vendas."
    )
    abaixo_do_minimo = serializers.BooleanField(read_only=True)

    class Meta:
        model = Produto
        fields = [
            "id",
            "categoria",
            "categoria_detalhe",
            "codigo_interno",
            "codigo_barras",
            "nome",
            "marca",
            "apresentacao",
            "ncm",
            "preco_unitario_centavos",
            "unidades_por_caixa",
            "estoque_atual_unidades",
            "estoque_minimo_unidades",
            "abaixo_do_minimo",
            "ativo",
        ]
        read_only_fields = ["id"]
        # Unicidade validada no service (com mensagens próprias e sem diferenciar maiúsculas).
        extra_kwargs = {"codigo_interno": {"validators": []}}

    def validate_codigo_interno(self, valor):
        if not valor.strip():
            raise serializers.ValidationError("Informe o código interno.")
        return valor

    def validate_nome(self, valor):
        if not valor.strip():
            raise serializers.ValidationError("Informe o nome do produto.")
        return valor
