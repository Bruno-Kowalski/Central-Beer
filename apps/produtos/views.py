from drf_spectacular.utils import OpenApiExample, OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.response import Response

from apps.core.permissions import SomenteLeituraOuAdministrador
from apps.core.serializers import respostas_erro

from . import selectors, services
from .filters import CategoriaFilter, ProdutoFilter
from .serializers import CategoriaSerializer, ProdutoSerializer

ERROS_LEITURA = respostas_erro(401, 404)
ERROS_ESCRITA = respostas_erro(400, 401, 403, 404)


@extend_schema_view(
    list=extend_schema(summary="Listar categorias", responses={200: CategoriaSerializer(many=True), **respostas_erro(401)}),
    retrieve=extend_schema(summary="Detalhar categoria", responses={200: CategoriaSerializer, **ERROS_LEITURA}),
    create=extend_schema(summary="Cadastrar categoria", description="Somente administradores.",
                         responses={201: CategoriaSerializer, **respostas_erro(400, 401, 403)}),
    update=extend_schema(summary="Atualizar categoria", description="Somente administradores.",
                         responses={200: CategoriaSerializer, **ERROS_ESCRITA}),
    partial_update=extend_schema(summary="Atualizar categoria parcialmente", description="Somente administradores. "
                                 "Use `{\"ativo\": false}` para inativar.",
                                 responses={200: CategoriaSerializer, **ERROS_ESCRITA}),
    destroy=extend_schema(summary="Excluir categoria",
                          description="Somente administradores. Categoria com produtos vinculados não pode "
                                      "ser excluída (409): inative-a.",
                          responses={204: None, **respostas_erro(401, 403, 404, 409)}),
)
@extend_schema(tags=["Categorias"])
class CategoriaViewSet(viewsets.ModelViewSet):
    serializer_class = CategoriaSerializer
    permission_classes = [SomenteLeituraOuAdministrador]
    filterset_class = CategoriaFilter
    ordering_fields = ["nome", "id"]
    ordering = ["nome"]

    def get_queryset(self):
        return selectors.listar_categorias()

    def perform_create(self, serializer):
        serializer.instance = services.criar_categoria(**serializer.validated_data)

    def perform_update(self, serializer):
        serializer.instance = services.atualizar_categoria(serializer.instance, **serializer.validated_data)

    def perform_destroy(self, instance):
        services.excluir_categoria(instance)


EXEMPLO_PRODUTO = OpenApiExample(
    "Cerveja lata",
    value={
        "categoria": 1,
        "codigo_interno": "CERV-001",
        "codigo_barras": "7891234567890",
        "nome": "Cerveja Pilsen Lata",
        "marca": "Marca Exemplo",
        "apresentacao": "Lata 350 ml",
        "preco_unitario_centavos": 450,
        "unidades_por_caixa": 12,
        "estoque_minimo_unidades": 24,
        "ativo": True,
    },
    request_only=True,
)


@extend_schema_view(
    list=extend_schema(
        summary="Listar produtos",
        description="Busca por nome, marca, código interno ou de barras (`busca`) e filtros por "
                    "categoria, situação e estoque abaixo do mínimo.",
        responses={200: ProdutoSerializer(many=True), **respostas_erro(401)},
    ),
    retrieve=extend_schema(summary="Detalhar produto", responses={200: ProdutoSerializer, **ERROS_LEITURA}),
    create=extend_schema(
        summary="Cadastrar produto",
        description="Somente administradores. O estoque começa em 0 e só muda por entradas/ajustes de "
                    "estoque e vendas. A categoria precisa estar ativa.",
        examples=[EXEMPLO_PRODUTO],
        responses={201: ProdutoSerializer, **respostas_erro(400, 401, 403, 409)},
    ),
    update=extend_schema(summary="Atualizar produto", description="Somente administradores.",
                         responses={200: ProdutoSerializer, **respostas_erro(400, 401, 403, 404, 409)}),
    partial_update=extend_schema(summary="Atualizar produto parcialmente",
                                 description="Somente administradores. Use `{\"ativo\": false}` para inativar.",
                                 responses={200: ProdutoSerializer, **respostas_erro(400, 401, 403, 404, 409)}),
    destroy=extend_schema(
        summary="Excluir produto",
        description="Somente administradores. Produto com histórico de vendas ou movimentações não "
                    "pode ser excluído (409): inative-o.",
        responses={204: None, **respostas_erro(401, 403, 404, 409)},
    ),
)
@extend_schema(tags=["Produtos"])
class ProdutoViewSet(viewsets.ModelViewSet):
    serializer_class = ProdutoSerializer
    permission_classes = [SomenteLeituraOuAdministrador]
    filterset_class = ProdutoFilter
    ordering_fields = ["nome", "codigo_interno", "preco_unitario_centavos", "estoque_atual_unidades", "id"]
    ordering = ["nome"]

    def get_queryset(self):
        return selectors.listar_produtos()

    def perform_create(self, serializer):
        serializer.instance = services.criar_produto(**serializer.validated_data)

    def perform_update(self, serializer):
        serializer.instance = services.atualizar_produto(serializer.instance, **serializer.validated_data)

    def perform_destroy(self, instance):
        services.excluir_produto(instance)

    @extend_schema(
        summary="Buscar produto pelo código de barras",
        description="Atalho do PDV: devolve o produto **ativo** com o código de barras informado.",
        parameters=[OpenApiParameter("codigo", str, OpenApiParameter.PATH, description="Código de barras.")],
        filters=False,
        responses={200: ProdutoSerializer, **ERROS_LEITURA},
    )
    @action(detail=False, methods=["get"], url_path=r"codigo-barras/(?P<codigo>[^/]+)", pagination_class=None)
    def codigo_barras(self, request, codigo=None):
        produto = selectors.buscar_produto_ativo_por_codigo_barras(codigo)
        if produto is None:
            raise NotFound("Nenhum produto ativo com este código de barras.")
        return Response(ProdutoSerializer(produto).data, status=status.HTTP_200_OK)
