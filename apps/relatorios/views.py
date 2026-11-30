from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.caixa.selectors import listar_caixas
from apps.core.permissions import EhAdministrador
from apps.core.serializers import respostas_erro

from . import selectors
from .csv import reais, resposta_csv
from .serializers import (
    FiltroEstoqueSerializer,
    FiltroFechamentoSerializer,
    FiltroVendasSerializer,
    RelatorioEstoqueSerializer,
    RelatorioFechamentoSerializer,
    RelatorioVendasSerializer,
)

TAGS = ["Relatórios"]
MENSAGEM_VAZIO = "Nenhum registro atende aos filtros informados."
PARAM_FORMATO = OpenApiParameter("formato", str, enum=["json", "csv"], description="json (padrão) ou csv.")
CSV = OpenApiResponse(OpenApiTypes.STR, description="Arquivo CSV (separador `;`, UTF-8 com BOM, valores em reais).")


def _respostas(serializer):
    return {(200, "application/json"): serializer, (200, "text/csv"): CSV, **respostas_erro(400, 401, 403)}


def _hoje():
    return timezone.localdate().isoformat()


class RelatorioEstoqueView(APIView):
    permission_classes = [EhAdministrador]

    @extend_schema(
        tags=TAGS,
        summary="Relatório de estoque",
        description="Somente administradores. Saldo, mínimo e valor em estoque (saldo × preço) por produto, "
                    "com totais. `?formato=csv` exporta a planilha.",
        parameters=[
            PARAM_FORMATO,
            OpenApiParameter("categoria", int, description="ID da categoria."),
            OpenApiParameter("ativo", bool),
            OpenApiParameter("abaixo_minimo", bool, description="Saldo menor ou igual ao mínimo."),
            OpenApiParameter("busca", str, description="Nome, marca, código interno ou de barras."),
        ],
        responses=_respostas(RelatorioEstoqueSerializer),
    )
    def get(self, request):
        filtros = FiltroEstoqueSerializer(data=request.query_params.dict())
        filtros.is_valid(raise_exception=True)
        formato = filtros.validated_data.pop("formato")
        dados = selectors.relatorio_estoque(**filtros.validated_data)

        if formato == "csv":
            return resposta_csv(
                f"relatorio-estoque-{_hoje()}.csv",
                ["Código interno", "Código de barras", "Produto", "Categoria", "Unidades por caixa",
                 "Estoque atual (un.)", "Estoque mínimo (un.)", "Abaixo do mínimo", "Preço unitário (R$)",
                 "Valor em estoque (R$)", "Ativo"],
                [[i["codigo_interno"], i["codigo_barras"], i["nome"], i["categoria"], i["unidades_por_caixa"],
                  i["estoque_atual_unidades"], i["estoque_minimo_unidades"], i["abaixo_do_minimo"],
                  reais(i["preco_unitario_centavos"]), reais(i["valor_em_estoque_centavos"]), i["ativo"]]
                 for i in dados["itens"]],
            )
        dados["mensagem"] = None if dados["itens"] else MENSAGEM_VAZIO
        return Response(RelatorioEstoqueSerializer(dados).data)


class RelatorioVendasView(APIView):
    permission_classes = [EhAdministrador]

    @extend_schema(
        tags=TAGS,
        summary="Relatório de vendas",
        description=(
            "Somente administradores. Totais do período (finalizadas e canceladas, ticket médio), vendas por "
            "forma de pagamento, por produto e por dia, e a lista de vendas. Período padrão: hoje; máximo de "
            "366 dias; datas no fuso de Brasília. `?formato=csv` exporta a lista de vendas."
        ),
        parameters=[
            PARAM_FORMATO,
            OpenApiParameter("data_inicio", OpenApiTypes.DATE, description="AAAA-MM-DD. Padrão: hoje."),
            OpenApiParameter("data_fim", OpenApiTypes.DATE, description="AAAA-MM-DD. Padrão: a data inicial."),
            OpenApiParameter("caixa", int, description="ID do caixa."),
            OpenApiParameter("atendente", int, description="ID do atendente."),
            OpenApiParameter("produto", int, description="Somente vendas que contêm o produto."),
            OpenApiParameter("status", str, enum=["FINALIZADA", "CANCELADA"],
                             description="Filtra só a lista de vendas."),
        ],
        responses=_respostas(RelatorioVendasSerializer),
    )
    def get(self, request):
        filtros = FiltroVendasSerializer(data=request.query_params.dict())
        filtros.is_valid(raise_exception=True)
        formato = filtros.validated_data.pop("formato")
        dados = selectors.relatorio_vendas(**filtros.validated_data)

        if formato == "csv":
            periodo = dados["periodo"]
            return resposta_csv(
                f"relatorio-vendas-{periodo['data_inicio']}-a-{periodo['data_fim']}.csv",
                ["Venda", "Data/hora", "Caixa", "Atendente", "Status", "Total (R$)", "Formas de pagamento",
                 "Cancelada em", "Motivo do cancelamento"],
                [[v["id"], v["realizada_em"], v["caixa"], v["atendente"], v["status"], reais(v["total_centavos"]),
                  ", ".join(v["formas_pagamento"]), v["cancelada_em"], v["motivo_cancelamento"]]
                 for v in dados["vendas"]],
            )
        dados["mensagem"] = None if dados["vendas"] else MENSAGEM_VAZIO
        return Response(RelatorioVendasSerializer(dados).data)


class RelatorioFechamentoView(APIView):
    permission_classes = [EhAdministrador]

    @extend_schema(
        tags=TAGS,
        summary="Relatório de fechamento de caixa",
        description=(
            "Somente administradores. Resumo do caixa, esperado × conferido × diferença por forma de pagamento "
            "e as retiradas/reforços. Para caixa ainda aberto, conferido e diferença vêm nulos. "
            "`?formato=csv` exporta a conferência por forma."
        ),
        parameters=[PARAM_FORMATO],
        responses={**_respostas(RelatorioFechamentoSerializer), **respostas_erro(404)},
    )
    def get(self, request, pk):
        filtros = FiltroFechamentoSerializer(data=request.query_params.dict())
        filtros.is_valid(raise_exception=True)
        caixa = get_object_or_404(listar_caixas().prefetch_related("conferencias"), pk=pk)
        dados = selectors.relatorio_fechamento(caixa)

        if filtros.validated_data["formato"] == "csv":
            return resposta_csv(
                f"relatorio-fechamento-caixa-{caixa.pk}.csv",
                ["Forma de pagamento", "Vendas (R$)", "Esperado (R$)", "Conferido (R$)", "Diferença (R$)"],
                [[f["forma_pagamento"], reais(f["vendas_centavos"]), reais(f["esperado_centavos"]),
                  reais(f["conferido_centavos"]), reais(f["diferenca_centavos"])]
                 for f in dados["formas"]],
            )
        return Response(RelatorioFechamentoSerializer(dados).data)
