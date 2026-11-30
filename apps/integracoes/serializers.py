from rest_framework import serializers

from apps.usuarios.serializers import UsuarioNomeSerializer
from apps.vendas.models import Venda

from .models import NotaFiscal


class NotaFiscalSerializer(serializers.ModelSerializer):
    """NFC-e da venda. A referência e o token da Focus nunca são expostos."""

    solicitada_por = UsuarioNomeSerializer(read_only=True)
    venda_total_centavos = serializers.IntegerField(source="venda.total_centavos", read_only=True)
    venda_status = serializers.ChoiceField(source="venda.status", choices=Venda.Status.choices, read_only=True)
    cancelavel_ate = serializers.DateTimeField(
        read_only=True, allow_null=True, help_text="Prazo para cancelar (30 min após a autorização); nulo se não se aplica."
    )
    cancelavel = serializers.BooleanField(read_only=True, help_text="Autorizada e ainda dentro do prazo de cancelamento.")

    class Meta:
        model = NotaFiscal
        fields = [
            "id",
            "venda",
            "venda_total_centavos",
            "venda_status",
            "ambiente",
            "status",
            "chave",
            "numero",
            "serie",
            "mensagem",
            "url_danfe",
            "url_qrcode",
            "tentativas",
            "criada_em",
            "solicitada_por",
            "solicitada_em",
            "autorizada_em",
            "cancelavel_ate",
            "cancelavel",
            "cancelada_em",
            "justificativa_cancelamento",
        ]
        read_only_fields = fields


class ContagemNotasSerializer(serializers.Serializer):
    total = serializers.IntegerField()
    pendentes = serializers.IntegerField()
    autorizadas = serializers.IntegerField()
    canceladas = serializers.IntegerField()
    rejeitadas = serializers.IntegerField()
    descartadas = serializers.IntegerField()



class ResultadoLoteSerializer(serializers.Serializer):
    processadas = serializers.IntegerField()
    autorizadas = serializers.IntegerField()
    rejeitadas = serializers.IntegerField()
    pendentes = serializers.IntegerField(help_text="Continuaram pendentes nesta rodada (ex.: Focus fora do ar).")
    restantes = serializers.IntegerField(help_text="Notas ainda não autorizadas no total, incluindo rejeitadas.")


class ConfiguracaoFiscalSerializer(serializers.Serializer):
    modo = serializers.ChoiceField(choices=[("simulado", "Simulado"), ("homologacao", "Homologação"),
                                            ("producao", "Produção")])
    ambiente = serializers.ChoiceField(choices=NotaFiscal.Ambiente.choices)
    descricao = serializers.CharField()
    com_valor_fiscal = serializers.BooleanField()
    configurada = serializers.BooleanField(help_text="Falso no modo real sem token ou CNPJ do emitente.")
