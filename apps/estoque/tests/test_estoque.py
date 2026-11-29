from datetime import datetime
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.db import IntegrityError, transaction
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.core.exceptions import RegraNegocioError
from apps.estoque import services
from apps.estoque.models import MovimentacaoEstoque
from apps.produtos.models import Categoria, Produto
from apps.usuarios.models import Usuario

URL_SALDOS = "/api/v1/estoque/"
URL_ENTRADAS = "/api/v1/estoque/entradas/"
URL_AJUSTES = "/api/v1/estoque/ajustes/"
URL_MOVIMENTACOES = "/api/v1/movimentacoes/"
BRASILIA = ZoneInfo("America/Sao_Paulo")
Tipo = MovimentacaoEstoque.Tipo


class BaseEstoqueTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = Usuario.objects.create_user(
            "admin", "Ana Admin", "Senha-Forte-123", perfil=Usuario.Perfil.ADMINISTRADOR
        )
        cls.atendente = Usuario.objects.create_user("atendente", "Beto Atendente", "Senha-Forte-123")
        cls.categoria = Categoria.objects.create(nome="Cervejas")

    def setUp(self):
        cache.clear()
        self.autenticar(self.admin)
        self.lata = Produto.objects.create(
            categoria=self.categoria, codigo_interno="CERV-001", nome="Cerveja Lata",
            preco_unitario_centavos=450, unidades_por_caixa=12, estoque_minimo_unidades=24,
        )

    def autenticar(self, usuario):
        token = RefreshToken.for_user(usuario).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def saldo(self, produto=None):
        produto = produto or self.lata
        produto.refresh_from_db()
        return produto.estoque_atual_unidades

    def entrada(self, quantidade, modo="UNIDADE", produto=None, **extra):
        produto = produto or self.lata
        dados = {"produto_id": produto.id, "modo": modo, "quantidade": quantidade, **extra}
        return self.client.post(URL_ENTRADAS, dados, format="json")

    def ajuste(self, tipo, quantidade, motivo="Inventário", produto=None):
        produto = produto or self.lata
        dados = {"produto_id": produto.id, "tipo": tipo, "quantidade_unidades": quantidade, "motivo": motivo}
        return self.client.post(URL_AJUSTES, dados, format="json")


class EntradaTests(BaseEstoqueTest):
    def test_entrada_por_caixa_converte_para_unidades(self):
        resposta = self.entrada(2, modo="CAIXA", motivo="NF 1234")
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(resposta.data["tipo"], "ENTRADA")
        self.assertEqual(resposta.data["quantidade_unidades"], 24)
        self.assertEqual(resposta.data["saldo_resultante_unidades"], 24)
        self.assertEqual(resposta.data["motivo"], "NF 1234")
        self.assertEqual(self.saldo(), 24)

    def test_entrada_por_unidade_e_acumulada(self):
        self.entrada(5)
        resposta = self.entrada(7)
        self.assertEqual(resposta.data["saldo_resultante_unidades"], 12)
        self.assertEqual(self.saldo(), 12)

    def test_modo_padrao_e_unidade_e_motivo_opcional(self):
        resposta = self.client.post(URL_ENTRADAS, {"produto_id": self.lata.id, "quantidade": 3}, format="json")
        self.assertEqual(resposta.status_code, 201)
        self.assertEqual(resposta.data["quantidade_unidades"], 3)
        self.assertEqual(resposta.data["motivo"], "")

    def test_registra_usuario_e_data(self):
        resposta = self.entrada(1)
        self.assertEqual(resposta.data["usuario"], {"id": self.admin.id, "nome": "Ana Admin"})
        self.assertIsNotNone(resposta.data["realizado_em"])
        self.assertTrue(resposta.data["realizado_em"].endswith("-03:00"))

    def test_quantidade_invalida(self):
        for quantidade in (0, -3, 2.5, "abc"):
            with self.subTest(quantidade=quantidade):
                resposta = self.entrada(quantidade)
                self.assertEqual(resposta.status_code, 400)
                self.assertIn("quantidade", resposta.data["erros"])
        self.assertEqual(self.saldo(), 0)

    def test_modo_invalido(self):
        resposta = self.entrada(1, modo="PACOTE")
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("modo", resposta.data["erros"])

    def test_produto_inexistente(self):
        resposta = self.client.post(URL_ENTRADAS, {"produto_id": 99999, "quantidade": 1}, format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "produto_nao_encontrado")

    def test_produto_inativo_nao_recebe_entrada(self):
        Produto.objects.filter(pk=self.lata.pk).update(ativo=False)
        resposta = self.entrada(1)
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "produto_inativo")
        self.assertFalse(MovimentacaoEstoque.objects.exists())

    def test_atendente_nao_registra_entrada(self):
        self.autenticar(self.atendente)
        self.assertEqual(self.entrada(1).status_code, 403)
        self.assertEqual(self.saldo(), 0)


class AjusteTests(BaseEstoqueTest):
    def setUp(self):
        super().setUp()
        self.entrada(10)

    def test_ajuste_positivo(self):
        resposta = self.ajuste("AJUSTE_POSITIVO", 3, motivo="Contagem física")
        self.assertEqual(resposta.status_code, 201)
        self.assertEqual(resposta.data["saldo_resultante_unidades"], 13)
        self.assertEqual(self.saldo(), 13)

    def test_ajuste_negativo(self):
        resposta = self.ajuste("AJUSTE_NEGATIVO", 4, motivo="Quebra")
        self.assertEqual(resposta.status_code, 201)
        self.assertEqual(self.saldo(), 6)

    def test_ajuste_negativo_ate_zero_e_permitido(self):
        self.assertEqual(self.ajuste("AJUSTE_NEGATIVO", 10).status_code, 201)
        self.assertEqual(self.saldo(), 0)

    def test_ajuste_negativo_nao_deixa_saldo_negativo(self):
        resposta = self.ajuste("AJUSTE_NEGATIVO", 11)
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "estoque_insuficiente")
        self.assertEqual(self.saldo(), 10)
        self.assertEqual(MovimentacaoEstoque.objects.count(), 1)  # só a entrada inicial

    def test_motivo_obrigatorio(self):
        for motivo in ("", "   "):
            with self.subTest(motivo=repr(motivo)):
                resposta = self.ajuste("AJUSTE_POSITIVO", 1, motivo=motivo)
                self.assertEqual(resposta.status_code, 400)
                self.assertEqual(resposta.data["erros"]["motivo"], ["Informe o motivo do ajuste."])
        sem_motivo = self.client.post(
            URL_AJUSTES,
            {"produto_id": self.lata.id, "tipo": "AJUSTE_POSITIVO", "quantidade_unidades": 1},
            format="json",
        )
        self.assertEqual(sem_motivo.status_code, 400)
        self.assertEqual(self.saldo(), 10)

    def test_tipo_de_ajuste_invalido(self):
        for tipo in ("ENTRADA", "VENDA", "ESTORNO", "OUTRO"):
            with self.subTest(tipo=tipo):
                resposta = self.ajuste(tipo, 1)
                self.assertEqual(resposta.status_code, 400)
                self.assertIn("tipo", resposta.data["erros"])

    def test_ajuste_permitido_em_produto_inativo(self):
        Produto.objects.filter(pk=self.lata.pk).update(ativo=False)
        self.assertEqual(self.ajuste("AJUSTE_NEGATIVO", 10, motivo="Zerar saldo residual").status_code, 201)
        self.assertEqual(self.saldo(), 0)

    def test_atendente_nao_ajusta(self):
        self.autenticar(self.atendente)
        self.assertEqual(self.ajuste("AJUSTE_POSITIVO", 1).status_code, 403)


class ServicesTests(BaseEstoqueTest):
    def test_service_rejeita_motivo_vazio(self):
        with self.assertRaises(RegraNegocioError) as ctx:
            services.registrar_ajuste(
                produto_id=self.lata.id, usuario=self.admin, tipo=Tipo.AJUSTE_POSITIVO,
                quantidade_unidades=1, motivo=" ",
            )
        self.assertEqual(ctx.exception.codigo, "motivo_obrigatorio")

    def test_aplicar_movimentacao_de_venda_baixa_e_bloqueia_saldo_negativo(self):
        services.registrar_entrada(produto_id=self.lata.id, usuario=self.admin, quantidade=5)
        with transaction.atomic():
            produto = services.bloquear_produto(self.lata.id)
            services.aplicar_movimentacao(
                produto, usuario=self.atendente, tipo=Tipo.VENDA, quantidade_unidades=5
            )
        self.assertEqual(self.saldo(), 0)
        with self.assertRaises(RegraNegocioError), transaction.atomic():
            produto = services.bloquear_produto(self.lata.id)
            services.aplicar_movimentacao(produto, usuario=self.atendente, tipo=Tipo.VENDA, quantidade_unidades=1)
        self.assertEqual(self.saldo(), 0)

    def test_estorno_devolve_saldo(self):
        with transaction.atomic():
            produto = services.bloquear_produto(self.lata.id)
            mov = services.aplicar_movimentacao(
                produto, usuario=self.admin, tipo=Tipo.ESTORNO, quantidade_unidades=3, motivo="Cancelamento"
            )
        self.assertEqual(mov.saldo_resultante_unidades, 3)


class SaldosTests(BaseEstoqueTest):
    def setUp(self):
        super().setUp()
        self.long_neck = Produto.objects.create(
            categoria=self.categoria, codigo_interno="CERV-002", nome="Cerveja Long Neck",
            preco_unitario_centavos=700, estoque_minimo_unidades=6,
        )
        self.entrada(30)  # lata: 30 (> mínimo 24); long neck: 0 (<= mínimo 6)

    def test_atendente_consulta_saldos(self):
        self.autenticar(self.atendente)
        resposta = self.client.get(URL_SALDOS)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["count"], 2)
        lata = next(p for p in resposta.data["results"] if p["produto_id"] == self.lata.id)
        self.assertEqual(lata["estoque_atual_unidades"], 30)
        self.assertEqual(lata["categoria"], "Cervejas")
        self.assertFalse(lata["abaixo_do_minimo"])

    def test_filtros_abaixo_minimo_e_produto(self):
        abaixo = self.client.get(URL_SALDOS, {"abaixo_minimo": "true"}).data["results"]
        self.assertEqual([p["produto_id"] for p in abaixo], [self.long_neck.id])
        unico = self.client.get(URL_SALDOS, {"produto": self.lata.id}).data["results"]
        self.assertEqual([p["produto_id"] for p in unico], [self.lata.id])


class MovimentacoesTests(BaseEstoqueTest):
    def setUp(self):
        super().setUp()
        self.entrada(2, modo="CAIXA")
        self.ajuste("AJUSTE_NEGATIVO", 4, motivo="Quebra")

    def test_somente_admin_consulta_historico(self):
        self.autenticar(self.atendente)
        self.assertEqual(self.client.get(URL_MOVIMENTACOES).status_code, 403)
        mov = MovimentacaoEstoque.objects.first()
        self.assertEqual(self.client.get(f"{URL_MOVIMENTACOES}{mov.id}/").status_code, 403)

    def test_lista_mais_recente_primeiro(self):
        resposta = self.client.get(URL_MOVIMENTACOES)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual([m["tipo"] for m in resposta.data["results"]], ["AJUSTE_NEGATIVO", "ENTRADA"])
        self.assertEqual(resposta.data["results"][0]["produto"]["codigo_interno"], "CERV-001")

    def test_filtros_tipo_e_produto(self):
        self.assertEqual(self.client.get(URL_MOVIMENTACOES, {"tipo": "ENTRADA"}).data["count"], 1)
        self.assertEqual(self.client.get(URL_MOVIMENTACOES, {"produto": self.lata.id}).data["count"], 2)
        self.assertEqual(self.client.get(URL_MOVIMENTACOES, {"produto": 99999}).data["count"], 0)

    def test_filtro_por_periodo_usa_fuso_de_brasilia(self):
        # 23:30 de 10/11 em Brasília = 02:30 de 11/11 em UTC: deve contar como dia 10.
        MovimentacaoEstoque.objects.create(
            produto=self.lata, usuario=self.admin, tipo=Tipo.AJUSTE_POSITIVO,
            quantidade_unidades=1, saldo_resultante_unidades=21, motivo="Teste de data",
            realizado_em=datetime(2026, 11, 10, 23, 30, tzinfo=BRASILIA),
        )
        dia_10 = self.client.get(URL_MOVIMENTACOES, {"data_inicio": "2026-11-10", "data_fim": "2026-11-10"})
        self.assertEqual(dia_10.data["count"], 1)
        self.assertEqual(dia_10.data["results"][0]["motivo"], "Teste de data")
        dia_11 = self.client.get(URL_MOVIMENTACOES, {"data_inicio": "2026-11-11", "data_fim": "2026-11-11"})
        self.assertEqual(dia_11.data["count"], 0)

    def test_data_invalida(self):
        resposta = self.client.get(URL_MOVIMENTACOES, {"data_inicio": "2026-13-45"})
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("data_inicio", resposta.data["erros"])

    def test_detalhe(self):
        mov = MovimentacaoEstoque.objects.get(tipo=Tipo.ENTRADA)
        resposta = self.client.get(f"{URL_MOVIMENTACOES}{mov.id}/")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["quantidade_unidades"], 24)


class HistoricoProtegeProdutoTests(BaseEstoqueTest):
    def test_produto_com_movimentacao_nao_pode_ser_excluido(self):
        self.entrada(1)
        resposta = self.client.delete(f"/api/v1/produtos/{self.lata.id}/")
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "produto_com_historico")
        self.assertTrue(Produto.objects.filter(pk=self.lata.pk).exists())

    def test_estoque_nao_muda_pela_api_de_produtos(self):
        self.entrada(10)
        self.client.patch(f"/api/v1/produtos/{self.lata.id}/", {"estoque_atual_unidades": 0}, format="json")
        self.assertEqual(self.saldo(), 10)


class RestricoesBancoTests(BaseEstoqueTest):
    def _criar(self, **dados):
        padrao = dict(produto=self.lata, usuario=self.admin, tipo=Tipo.ENTRADA,
                      quantidade_unidades=1, saldo_resultante_unidades=1)
        padrao.update(dados)
        return MovimentacaoEstoque.objects.create(**padrao)

    def test_ajuste_sem_motivo_e_barrado_pelo_banco(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self._criar(tipo=Tipo.AJUSTE_NEGATIVO, motivo="")

    def test_quantidade_zero_e_barrada_pelo_banco(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self._criar(quantidade_unidades=0)

    def test_entrada_sem_motivo_e_aceita(self):
        self.assertEqual(self._criar(motivo="").motivo, "")
