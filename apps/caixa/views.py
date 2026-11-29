from drf_spectacular.utils import OpenApiExample, extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from apps.core.permissions import EhAtendenteOuAdministrador
from apps.core.serializers import respostas_erro

from . import selectors, services
from .filters import CaixaFilter
from .serializers import (
    AberturaCaixaSerializer,
    CaixaSerializer,
    FechamentoCaixaSerializer,
    MovimentacaoCaixaSerializer,
    NovaMovimentacaoCaixaSerializer,
    ResumoCaixaSerializer,
)

ACOES_OPERACIONAIS = {"abrir", "fechar", "movimentacoes_criar"}


@extend_schema_view(
    list=extend_schema(
        summary="Listar caixas",
        description="Histórico de caixas, do mais recente para o mais antigo.",
        responses={200: CaixaSerializer(many=True), **respostas_erro(401)},
    ),
    retrieve=extend_schema(summary="Detalhar caixa", responses={200: CaixaSerializer, **respostas_erro(401, 404)}),
)
@extend_schema(tags=["Caixa"])
class CaixaViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CaixaSerializer
    filterset_class = CaixaFilter
    ordering_fields = ["aberto_em", "id"]
    ordering = ["-aberto_em", "-id"]

    def get_queryset(self):
        return selectors.listar_caixas().prefetch_related("conferencias")

    def get_permissions(self):
        if self.action in ACOES_OPERACIONAIS:
            return [EhAtendenteOuAdministrador()]
        return [IsAuthenticated()]

    @extend_schema(
        summary="Caixa aberto no momento",
        description="Devolve o caixa aberto; 404 se nenhum estiver aberto.",
        filters=False,
        responses={200: CaixaSerializer, **respostas_erro(401, 404)},
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def atual(self, request):
        caixa = selectors.caixa_aberto()
        if caixa is None:
            raise NotFound("Nenhum caixa aberto no momento.")
        return Response(CaixaSerializer(caixa).data)

    @extend_schema(
        summary="Abrir caixa",
        description="Atendentes e administradores. Só pode haver um caixa aberto por vez (409 `caixa_ja_aberto`).",
        request=AberturaCaixaSerializer,
        responses={201: CaixaSerializer, **respostas_erro(400, 401, 403, 409)},
        examples=[OpenApiExample("Fundo de troco de R$ 100,00", value={"valor_inicial_centavos": 10000},
                                 request_only=True)],
    )
    @action(detail=False, methods=["post"])
    def abrir(self, request):
        entrada = AberturaCaixaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        caixa = services.abrir_caixa(usuario=request.user, **entrada.validated_data)
        return Response(CaixaSerializer(caixa).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        summary="Movimentações do caixa",
        description="Retiradas e reforços registrados no caixa.",
        filters=False,
        responses={200: MovimentacaoCaixaSerializer(many=True), **respostas_erro(401, 404)},
    )
    @action(detail=True, methods=["get"], url_path="movimentacoes", pagination_class=None)
    def movimentacoes(self, request, pk=None):
        caixa = self.get_object()
        itens = caixa.movimentacoes.select_related("usuario")
        return Response(MovimentacaoCaixaSerializer(itens, many=True).data)

    @extend_schema(
        summary="Registrar retirada ou reforço",
        description="Atendentes e administradores. Caixa precisa estar aberto; valor > 0 e motivo obrigatório. "
                    "A retirada não pode ser maior que o dinheiro esperado em caixa (`dinheiro_insuficiente`).",
        request=NovaMovimentacaoCaixaSerializer,
        responses={201: MovimentacaoCaixaSerializer, **respostas_erro(400, 401, 403, 404, 409)},
        examples=[OpenApiExample("Sangria", value={"tipo": "RETIRADA", "valor_centavos": 5000,
                                                   "motivo": "Depósito no cofre"}, request_only=True)],
    )
    @movimentacoes.mapping.post
    def movimentacoes_criar(self, request, pk=None):
        caixa = self.get_object()
        entrada = NovaMovimentacaoCaixaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        movimentacao = services.registrar_movimentacao(
            caixa_id=caixa.pk, usuario=request.user, **entrada.validated_data
        )
        return Response(MovimentacaoCaixaSerializer(movimentacao).data, status=status.HTTP_201_CREATED)

    @extend_schema(
        summary="Resumo do caixa",
        description="Valor inicial, vendas por forma, cancelamentos, reforços, retiradas e valor esperado por forma.",
        filters=False,
        responses={200: ResumoCaixaSerializer, **respostas_erro(401, 404)},
    )
    @action(detail=True, methods=["get"], pagination_class=None)
    def resumo(self, request, pk=None):
        caixa = self.get_object()
        return Response(ResumoCaixaSerializer(selectors.resumo_caixa(caixa)).data)

    @extend_schema(
        summary="Fechar caixa",
        description="Atendentes e administradores. Informe o valor conferido de cada forma de pagamento "
                    "(forma não informada conta como 0). Grava esperado, conferido e diferença "
                    "(conferido − esperado: negativo = falta) e devolve o resumo final.",
        request=FechamentoCaixaSerializer,
        responses={200: ResumoCaixaSerializer, **respostas_erro(400, 401, 403, 404, 409)},
        examples=[OpenApiExample(
            "Conferência",
            value={"conferencias": [
                {"forma_pagamento": "DINHEIRO", "valor_conferido_centavos": 15250},
                {"forma_pagamento": "PIX", "valor_conferido_centavos": 8000},
                {"forma_pagamento": "DEBITO", "valor_conferido_centavos": 0},
                {"forma_pagamento": "CREDITO", "valor_conferido_centavos": 12000},
            ]},
            request_only=True,
        )],
    )
    @action(detail=True, methods=["post"])
    def fechar(self, request, pk=None):
        caixa = self.get_object()
        entrada = FechamentoCaixaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        caixa = services.fechar_caixa(caixa_id=caixa.pk, usuario=request.user, conferidos=entrada.conferidos())
        caixa = selectors.listar_caixas().prefetch_related("conferencias").get(pk=caixa.pk)
        return Response(ResumoCaixaSerializer(selectors.resumo_caixa(caixa)).data)
