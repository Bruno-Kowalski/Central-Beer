from drf_spectacular.utils import OpenApiExample, OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, UserRateThrottle

from apps.core.permissions import EhAtendenteOuAdministrador
from apps.core.serializers import respostas_erro
from apps.integracoes import services as integracoes_services

from . import selectors, services
from .filters import VendaFilter
from .serializers import (
    AutorizacaoDescontoSerializer,
    AutorizarDescontoSerializer,
    CancelarVendaSerializer,
    FinalizarVendaSerializer,
    VendaDetalheSerializer,
    VendaResumoSerializer,
)

EXEMPLO_VENDA = OpenApiExample(
    "Venda com pagamento dividido",
    value={
        "operacao_uid": "6f1c2b9e-5c1a-4a7e-9d1e-3b1f2a0c9d11",
        "itens": [
            {"produto_id": 15, "modo_venda": "CAIXA", "quantidade": 2},
            {"produto_id": 22, "modo_venda": "UNIDADE", "quantidade": 3},
        ],
        "pagamentos": [
            {"forma": "PIX", "valor_aplicado_centavos": 8000},
            {"forma": "DINHEIRO", "valor_aplicado_centavos": 4750, "valor_recebido_centavos": 5000},
        ],
    },
    request_only=True,
)


@extend_schema_view(
    list=extend_schema(
        summary="Listar vendas",
        description="Filtros por período (fuso de Brasília), status, caixa e atendente. Sem os itens.",
        responses={200: VendaResumoSerializer(many=True), **respostas_erro(401)},
    ),
    retrieve=extend_schema(
        summary="Detalhar venda",
        description="Venda com itens (preços congelados na venda) e pagamentos.",
        responses={200: VendaDetalheSerializer, **respostas_erro(401, 404)},
    ),
)
@extend_schema(tags=["Vendas"])
class VendaViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    filterset_class = VendaFilter
    ordering_fields = ["realizada_em", "total_centavos", "id"]
    ordering = ["-realizada_em", "-id"]

    def get_queryset(self):
        if self.action == "list":
            return selectors.listar_vendas()
        return selectors.detalhar_vendas()

    def get_serializer_class(self):
        return VendaResumoSerializer if self.action == "list" else VendaDetalheSerializer

    def get_permissions(self):
        if self.action in {"create", "cancelar", "autorizar_desconto"}:
            return [EhAtendenteOuAdministrador()]
        return [IsAuthenticated()]

    def get_throttles(self):
        if self.action in {"cancelar", "autorizar_desconto"}:
            # Limita tentativas de senha do administrador.
            self.throttle_scope = "login"
            return [ScopedRateThrottle(), UserRateThrottle()]
        return super().get_throttles()

    def _detalhe(self, venda, status_http):
        venda = selectors.detalhar_vendas().get(pk=venda.pk)
        return Response(VendaDetalheSerializer(venda).data, status=status_http)

    @extend_schema(
        summary="Finalizar venda",
        description=(
            "Atendentes e administradores, com caixa aberto. Registra venda, itens, pagamentos e baixa de "
            "estoque numa única transação (qualquer erro desfaz tudo). O total e o troco são calculados "
            "pelo servidor. A soma de `valor_aplicado_centavos` deve ser igual ao total; troco só em dinheiro. "
            "Reenviar o mesmo `operacao_uid` devolve a venda já registrada com status 200. "
            "A NFC-e é preparada junto com a venda e enviada à SEFAZ logo em seguida: o resultado vem em "
            "`nota_fiscal` (AUTORIZADA, ou pendente para reenvio se a Focus falhar; a venda vale mesmo assim)."
        ),
        request=FinalizarVendaSerializer,
        responses={
            201: OpenApiResponse(VendaDetalheSerializer, description="Venda registrada."),
            200: OpenApiResponse(VendaDetalheSerializer, description="Operação repetida: venda já registrada."),
            **respostas_erro(400, 401, 403, 409),
        },
        examples=[EXEMPLO_VENDA],
    )
    def create(self, request):
        entrada = FinalizarVendaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        venda, criada = services.finalizar_venda(usuario=request.user, **entrada.validated_data)
        # Já com a venda gravada: envia a NFC-e à SEFAZ. Falha não desfaz a venda (a nota fica pendente).
        integracoes_services.transmitir_automaticamente(venda, usuario=request.user)
        return self._detalhe(venda, status.HTTP_201_CREATED if criada else status.HTTP_200_OK)

    @extend_schema(
        summary="Autorizar desconto",
        description=(
            "Atendentes e administradores. Confere a senha de um administrador (o próprio, se quem pede é admin) "
            "e devolve uma autorização assinada, válida por 15 minutos, só para este usuário e este desconto "
            "(tipo, valor e motivo). Envie-a em `desconto.autorizacao` ao finalizar a venda: assim a senha não "
            "viaja de novo. Limite de 10 tentativas por minuto."
        ),
        request=AutorizarDescontoSerializer,
        responses={200: AutorizacaoDescontoSerializer, **respostas_erro(400, 401, 403, 429)},
        examples=[
            OpenApiExample("10% com senha do admin", value={
                "tipo": "PERCENTUAL", "valor": 1000, "motivo": "Cliente fiel",
                "autorizador_username": "admin", "autorizador_senha": "senha-do-admin"}, request_only=True),
            OpenApiExample("R$ 5,00 (admin logado)", value={"tipo": "VALOR", "valor": 500, "motivo": "Avaria na embalagem"},
                           request_only=True),
        ],
    )
    @action(detail=False, methods=["post"], url_path="autorizar-desconto")
    def autorizar_desconto(self, request):
        entrada = AutorizarDescontoSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        autorizacao, autorizador = services.autorizar_desconto(usuario=request.user, **entrada.validated_data)
        dados = {"autorizacao": autorizacao, "autorizador": autorizador,
                 "validade_segundos": services.VALIDADE_AUTORIZACAO_DESCONTO}
        return Response(AutorizacaoDescontoSerializer(dados).data)

    @extend_schema(
        summary="Cancelar venda",
        description=(
            "Cancelamento integral de venda FINALIZADA do caixa aberto, com motivo. Administrador autoriza o "
            "próprio cancelamento; atendente precisa informar usuário e senha de um administrador "
            "(403 se inválidos). Estorna o estoque de cada item e preserva a venda original. "
            "Se a venda tem NFC-e autorizada, a nota é cancelada antes na Focus NFe (até 30 minutos após a "
            "emissão): se a Focus recusar (409 `nota_fiscal_nao_cancelada`) ou estiver indisponível (502), a "
            "venda não é cancelada. Limite de 10 tentativas por minuto."
        ),
        request=CancelarVendaSerializer,
        responses={200: VendaDetalheSerializer, **respostas_erro(400, 401, 403, 404, 409, 429, 502)},
        examples=[
            OpenApiExample("Administrador", value={"motivo": "Cliente desistiu da compra"}, request_only=True),
            OpenApiExample(
                "Atendente com autorização",
                value={"motivo": "Produto com defeito", "autorizador_username": "admin",
                       "autorizador_senha": "senha-do-admin"},
                request_only=True,
            ),
        ],
    )
    @action(detail=True, methods=["post"])
    def cancelar(self, request, pk=None):
        venda = self.get_object()
        entrada = CancelarVendaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        venda = services.cancelar_venda(venda_id=venda.pk, usuario=request.user, **entrada.validated_data)
        return self._detalhe(venda, status.HTTP_200_OK)
