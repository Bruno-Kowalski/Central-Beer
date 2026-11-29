from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import EhAdministrador
from apps.core.serializers import respostas_erro

from . import selectors, services
from .filters import MovimentacaoEstoqueFilter, SaldoEstoqueFilter
from .serializers import (
    AjusteEstoqueSerializer,
    EntradaEstoqueSerializer,
    MovimentacaoEstoqueSerializer,
    SaldoEstoqueSerializer,
)

TAGS = ["Estoque"]


@extend_schema(
    tags=TAGS,
    summary="Consultar saldos de estoque",
    description="Saldo atual (em unidades) de cada produto, com indicação de estoque abaixo do mínimo "
                "(saldo menor ou igual ao mínimo).",
    responses={200: SaldoEstoqueSerializer(many=True), **respostas_erro(401)},
)
class SaldoEstoqueView(generics.ListAPIView):
    serializer_class = SaldoEstoqueSerializer
    permission_classes = [IsAuthenticated]
    filterset_class = SaldoEstoqueFilter
    ordering_fields = ["nome", "codigo_interno", "estoque_atual_unidades"]
    ordering = ["nome"]

    def get_queryset(self):
        return selectors.listar_saldos()


@extend_schema(
    tags=TAGS,
    summary="Histórico de movimentações",
    description="Somente administradores. Filtros por produto, tipo, usuário e período (datas no fuso de Brasília).",
    responses={200: MovimentacaoEstoqueSerializer(many=True), **respostas_erro(401, 403)},
)
class MovimentacaoEstoqueListView(generics.ListAPIView):
    serializer_class = MovimentacaoEstoqueSerializer
    permission_classes = [EhAdministrador]
    filterset_class = MovimentacaoEstoqueFilter
    ordering_fields = ["realizado_em", "id"]
    ordering = ["-realizado_em", "-id"]

    def get_queryset(self):
        return selectors.listar_movimentacoes()


@extend_schema(
    tags=TAGS,
    summary="Detalhar movimentação",
    description="Somente administradores.",
    responses={200: MovimentacaoEstoqueSerializer, **respostas_erro(401, 403, 404)},
)
class MovimentacaoEstoqueDetailView(generics.RetrieveAPIView):
    serializer_class = MovimentacaoEstoqueSerializer
    permission_classes = [EhAdministrador]

    def get_queryset(self):
        return selectors.listar_movimentacoes()


class EntradaEstoqueView(APIView):
    permission_classes = [EhAdministrador]

    @extend_schema(
        tags=TAGS,
        summary="Registrar entrada de mercadoria",
        description="Somente administradores. Por CAIXA, a quantidade é multiplicada por "
                    "`unidades_por_caixa` do produto. Produto inativo não recebe entrada.",
        request=EntradaEstoqueSerializer,
        responses={201: MovimentacaoEstoqueSerializer, **respostas_erro(400, 401, 403)},
        examples=[
            OpenApiExample("Duas caixas", value={"produto_id": 1, "modo": "CAIXA", "quantidade": 2,
                                                  "motivo": "NF 1234"}, request_only=True),
            OpenApiExample("Unidades avulsas", value={"produto_id": 1, "modo": "UNIDADE", "quantidade": 6},
                           request_only=True),
        ],
    )
    def post(self, request):
        entrada = EntradaEstoqueSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        movimentacao = services.registrar_entrada(usuario=request.user, **entrada.validated_data)
        return Response(MovimentacaoEstoqueSerializer(movimentacao).data, status=status.HTTP_201_CREATED)


class AjusteEstoqueView(APIView):
    permission_classes = [EhAdministrador]

    @extend_schema(
        tags=TAGS,
        summary="Registrar ajuste de estoque",
        description="Somente administradores. Motivo obrigatório. O ajuste negativo não pode deixar o "
                    "saldo abaixo de zero (`estoque_insuficiente`).",
        request=AjusteEstoqueSerializer,
        responses={201: MovimentacaoEstoqueSerializer, **respostas_erro(400, 401, 403)},
        examples=[
            OpenApiExample("Quebra", value={"produto_id": 1, "tipo": "AJUSTE_NEGATIVO", "quantidade_unidades": 2,
                                            "motivo": "Garrafas quebradas no depósito"}, request_only=True),
        ],
    )
    def post(self, request):
        ajuste = AjusteEstoqueSerializer(data=request.data)
        ajuste.is_valid(raise_exception=True)
        movimentacao = services.registrar_ajuste(usuario=request.user, **ajuste.validated_data)
        return Response(MovimentacaoEstoqueSerializer(movimentacao).data, status=status.HTTP_201_CREATED)
