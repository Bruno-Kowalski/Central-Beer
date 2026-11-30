from django.conf import settings
from django.db.models import Count, Q
from django_filters.utils import translate_validation
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.permissions import EhAtendenteOuAdministrador
from apps.core.serializers import respostas_erro

from . import services
from .filters import SITUACOES, NotaFiscalFilter
from .models import NotaFiscal
from .serializers import (
    ConfiguracaoFiscalSerializer,
    ContagemNotasSerializer,
    NotaFiscalSerializer,
    ResultadoLoteSerializer,
)
from .services import AMBIENTE_POR_MODO

PERIODO = [
    OpenApiParameter("data_inicio", str, description="Preparadas a partir de (AAAA-MM-DD)."),
    OpenApiParameter("data_fim", str, description="Preparadas até (AAAA-MM-DD)."),
]


@extend_schema_view(
    list=extend_schema(
        summary="Listar notas fiscais",
        description="NFC-e das vendas, mais recentes primeiro. `situacao` agrupa as abas da tela: pendentes "
                    "(aguardando envio), autorizadas, canceladas, rejeitadas e descartadas (venda cancelada "
                    "antes da autorização).",
        responses={200: NotaFiscalSerializer(many=True), **respostas_erro(401)},
    ),
    retrieve=extend_schema(summary="Detalhar nota fiscal", responses={200: NotaFiscalSerializer, **respostas_erro(401, 404)}),
)
@extend_schema(tags=["Notas fiscais"])
class NotaFiscalViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = NotaFiscalSerializer
    filterset_class = NotaFiscalFilter
    ordering_fields = ["criada_em", "autorizada_em", "id"]
    ordering = ["-criada_em", "-id"]

    def get_queryset(self):
        return NotaFiscal.objects.select_related("venda", "solicitada_por")

    def get_permissions(self):
        if self.action in {"transmitir", "transmitir_pendentes"}:
            return [EhAtendenteOuAdministrador()]
        return [IsAuthenticated()]

    @extend_schema(
        summary="Enviar (ou reenviar) a NFC-e à SEFAZ",
        description=(
            "Atendentes e administradores. Para notas pendentes, rejeitadas ou com falha de comunicação. Se a "
            "tentativa anterior ficou incerta (timeout), a mesma referência é consultada antes de emitir de novo, "
            "para não gerar nota em dobro. Nota já autorizada é devolvida sem novo envio. Rejeição volta com "
            "status REJEITADA e a mensagem da SEFAZ; falha de comunicação responde 502 e a nota segue pendente."
        ),
        request=None,
        responses={200: NotaFiscalSerializer, **respostas_erro(400, 401, 403, 404, 409, 502)},
    )
    @action(detail=True, methods=["post"])
    def transmitir(self, request, pk=None):
        nota = self.get_object()
        nota = services.transmitir_nfce(nota_id=nota.pk, usuario=request.user)
        return Response(NotaFiscalSerializer(nota).data)

    @extend_schema(
        summary="Enviar as NFC-e pendentes",
        description=f"Reenvia até {services.LIMITE_LOTE} notas pendentes (as mais antigas primeiro). Para na "
                    "primeira falha de comunicação. Rejeitadas ficam de fora: corrija e reenvie uma a uma.",
        request=None,
        responses={200: ResultadoLoteSerializer, **respostas_erro(401, 403)},
    )
    @action(detail=False, methods=["post"], url_path="transmitir-pendentes")
    def transmitir_pendentes(self, request):
        return Response(ResultadoLoteSerializer(services.transmitir_pendentes(usuario=request.user)).data)

    @extend_schema(
        summary="Contar notas por situação",
        description="Quantidade de notas em cada aba (mesmos filtros de período da listagem).",
        parameters=PERIODO,
        responses={200: ContagemNotasSerializer, **respostas_erro(400, 401)},
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def contagem(self, request):
        filtro = NotaFiscalFilter(
            {k: v for k, v in request.query_params.items() if k in {"data_inicio", "data_fim"}},
            queryset=NotaFiscal.objects.all(),
        )
        if not filtro.is_valid():
            raise translate_validation(filtro.errors)
        agregados = {nome: Count("id", filter=Q(status__in=status)) for nome, status in SITUACOES.items()}
        dados = filtro.qs.aggregate(total=Count("id"), **agregados)
        return Response(ContagemNotasSerializer(dados).data)

    @extend_schema(
        summary="Configuração da integração fiscal",
        description="Modo da integração (simulado, homologação ou produção), para o front avisar quando a nota "
                    "não tem valor fiscal. Nunca expõe o token.",
        responses={200: ConfiguracaoFiscalSerializer, **respostas_erro(401)},
    )
    @action(detail=False, methods=["get"], pagination_class=None, filter_backends=[])
    def configuracao(self, request):
        modo = settings.FOCUS_NFE_MODO
        ambiente = AMBIENTE_POR_MODO[modo]
        configurada = modo == "simulado" or (
            bool(settings.FOCUS_NFE_TOKEN) and len(settings.FOCUS_NFE_CNPJ_EMITENTE) == 14
        )
        dados = {
            "modo": modo,
            "ambiente": ambiente,
            "descricao": NotaFiscal.Ambiente(ambiente).label,
            "com_valor_fiscal": modo == "producao",
            "configurada": configurada,
        }
        return Response(ConfiguracaoFiscalSerializer(dados).data)
