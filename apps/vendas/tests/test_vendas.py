import uuid
from unittest import mock

from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.caixa.models import Caixa
from apps.estoque import services as estoque_services
from apps.estoque.models import MovimentacaoEstoque
from apps.produtos.models import Categoria, Produto
from apps.usuarios.models import Usuario
from apps.vendas import services
from apps.vendas.models import ItemVenda, Pagamento, Venda

URL = "/api/v1/vendas/"
SENHA = "Senha-Forte-123"


def uid():
    return str(uuid.uuid4())


class BaseVendaTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = Usuario.objects.create_user("admin", "Ana Admin", SENHA, perfil=Usuario.Perfil.ADMINISTRADOR)
        cls.atendente = Usuario.objects.create_user("atendente", "Beto Atendente", SENHA)
        cls.outro_atendente = Usuario.objects.create_user("atendente2", "Caio Atendente", SENHA)
        cls.categoria = Categoria.objects.create(nome="Cervejas")

    def setUp(self):
        cache.clear()
        self.lata = Produto.objects.create(
            categoria=self.categoria, codigo_interno="CERV-001", nome="Cerveja Lata",
            preco_unitario_centavos=450, unidades_por_caixa=12,
        )
        self.long_neck = Produto.objects.create(
            categoria=self.categoria, codigo_interno="CERV-002", nome="Cerveja Long Neck",
            preco_unitario_centavos=700, unidades_por_caixa=24,
        )
        estoque_services.registrar_entrada(produto_id=self.lata.id, usuario=self.admin, quantidade=48)
        estoque_services.registrar_entrada(produto_id=self.long_neck.id, usuario=self.admin, quantidade=10)
        self.caixa = Caixa.objects.create(operador_abertura=self.atendente, valor_inicial_centavos=10000)
        self.autenticar(self.atendente)

    def autenticar(self, usuario):
        token = RefreshToken.for_user(usuario).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def saldo(self, produto):
        produto.refresh_from_db()
        return produto.estoque_atual_unidades

    def vender(self, itens, pagamentos, operacao_uid=None):
        corpo = {"operacao_uid": operacao_uid or uid(), "itens": itens, "pagamentos": pagamentos}
        return self.client.post(URL, corpo, format="json")

    def venda_simples(self, quantidade=2, **pagamento):
        """quantidade latas a R$ 4,50, pagas em PIX (ou no pagamento informado)."""
        pagamento = pagamento or {"forma": "PIX", "valor_aplicado_centavos": 450 * quantidade}
        return self.vender([{"produto_id": self.lata.id, "quantidade": quantidade}], [pagamento])

    def cancelar(self, venda_id, motivo="Cliente desistiu", **extra):
        return self.client.post(f"{URL}{venda_id}/cancelar/", {"motivo": motivo, **extra}, format="json")


class FinalizarVendaTests(BaseVendaTest):
    def test_venda_completa_com_pagamento_dividido(self):
        # 2 caixas de lata (24 un × 450 = 10800) + 3 long neck (3 × 700 = 2100) = 12900
        resposta = self.vender(
            [
                {"produto_id": self.lata.id, "modo_venda": "CAIXA", "quantidade": 2},
                {"produto_id": self.long_neck.id, "modo_venda": "UNIDADE", "quantidade": 3},
            ],
            [
                {"forma": "PIX", "valor_aplicado_centavos": 8000},
                {"forma": "DINHEIRO", "valor_aplicado_centavos": 4900, "valor_recebido_centavos": 5000},
            ],
        )
        self.assertEqual(resposta.status_code, 201, resposta.data)
        dados = resposta.data
        self.assertEqual(dados["status"], "FINALIZADA")
        self.assertEqual(dados["total_centavos"], 12900)
        self.assertEqual(dados["troco_centavos"], 100)
        self.assertEqual(dados["atendente"]["id"], self.atendente.id)
        self.assertEqual(dados["caixa"], self.caixa.id)

        itens = {i["produto_id"]: i for i in dados["itens"]}
        self.assertEqual(itens[self.lata.id]["quantidade_unidades_baixadas"], 24)
        self.assertEqual(itens[self.lata.id]["unidades_por_caixa_snapshot"], 12)
        self.assertEqual(itens[self.lata.id]["subtotal_centavos"], 10800)
        self.assertEqual(itens[self.long_neck.id]["subtotal_centavos"], 2100)

        dinheiro = next(p for p in dados["pagamentos"] if p["forma"] == "DINHEIRO")
        self.assertEqual(dinheiro["troco_centavos"], 100)
        pix = next(p for p in dados["pagamentos"] if p["forma"] == "PIX")
        self.assertIsNone(pix["valor_recebido_centavos"])

    def test_baixa_estoque_e_registra_movimentacao_ligada_a_venda(self):
        resposta = self.vender([{"produto_id": self.lata.id, "modo_venda": "CAIXA", "quantidade": 1}],
                               [{"forma": "DEBITO", "valor_aplicado_centavos": 5400}])
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(self.saldo(self.lata), 36)
        mov = MovimentacaoEstoque.objects.get(tipo="VENDA")
        self.assertEqual(mov.venda_id, resposta.data["id"])
        self.assertEqual(mov.quantidade_unidades, 12)
        self.assertEqual(mov.saldo_resultante_unidades, 36)
        self.assertEqual(mov.usuario, self.atendente)

    def test_snapshot_de_preco_e_fator(self):
        venda_id = self.venda_simples(2).data["id"]
        Produto.objects.filter(pk=self.lata.pk).update(preco_unitario_centavos=999, unidades_por_caixa=6)
        item = self.client.get(f"{URL}{venda_id}/").data["itens"][0]
        self.assertEqual(item["preco_unitario_centavos_snapshot"], 450)
        self.assertEqual(item["unidades_por_caixa_snapshot"], 12)
        self.assertEqual(item["subtotal_centavos"], 900)

    def test_mesmo_produto_por_unidade_e_por_caixa(self):
        resposta = self.vender(
            [{"produto_id": self.lata.id, "modo_venda": "CAIXA", "quantidade": 3},
             {"produto_id": self.lata.id, "modo_venda": "UNIDADE", "quantidade": 12}],
            [{"forma": "CREDITO", "valor_aplicado_centavos": 48 * 450}],
        )
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(self.saldo(self.lata), 0)

    def test_total_do_front_e_ignorado(self):
        corpo = {
            "operacao_uid": uid(),
            "total_centavos": 1,
            "itens": [{"produto_id": self.lata.id, "quantidade": 2, "subtotal_centavos": 1,
                       "preco_unitario_centavos": 1}],
            "pagamentos": [{"forma": "PIX", "valor_aplicado_centavos": 900, "troco_centavos": 500}],
        }
        resposta = self.client.post(URL, corpo, format="json")
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(resposta.data["total_centavos"], 900)
        self.assertEqual(resposta.data["troco_centavos"], 0)

    def test_soma_dos_pagamentos_diferente_do_total(self):
        for valor in (899, 901):
            with self.subTest(valor=valor):
                resposta = self.venda_simples(2, forma="PIX", valor_aplicado_centavos=valor)
                self.assertEqual(resposta.status_code, 400)
                self.assertEqual(resposta.data["codigo"], "pagamento_divergente")
        self.assertFalse(Venda.objects.exists())
        self.assertEqual(self.saldo(self.lata), 48)

    def test_mesma_forma_pode_se_repetir(self):
        # Dois PIX (ex.: duas pessoas dividindo a conta).
        resposta = self.vender(
            [{"produto_id": self.lata.id, "quantidade": 2}],
            [{"forma": "PIX", "valor_aplicado_centavos": 400}, {"forma": "PIX", "valor_aplicado_centavos": 500}],
        )
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual([p["valor_aplicado_centavos"] for p in resposta.data["pagamentos"]], [400, 500])

    def test_sete_pagamentos_parciais_ate_zerar_o_total(self):
        # 10 latas = 4500, pagas em 7 lançamentos com formas repetidas e dois em dinheiro com troco.
        pagamentos = [
            {"forma": "CREDITO", "valor_aplicado_centavos": 1000},
            {"forma": "CREDITO", "valor_aplicado_centavos": 800},
            {"forma": "PIX", "valor_aplicado_centavos": 700},
            {"forma": "DEBITO", "valor_aplicado_centavos": 600},
            {"forma": "PIX", "valor_aplicado_centavos": 500},
            {"forma": "DINHEIRO", "valor_aplicado_centavos": 500, "valor_recebido_centavos": 500},
            {"forma": "DINHEIRO", "valor_aplicado_centavos": 400, "valor_recebido_centavos": 1000},
        ]
        resposta = self.vender([{"produto_id": self.lata.id, "quantidade": 10}], pagamentos)
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(len(resposta.data["pagamentos"]), 7)
        self.assertEqual(resposta.data["troco_centavos"], 600)

        resumo = self.client.get(f"/api/v1/caixas/{self.caixa.id}/resumo/").data
        self.assertEqual(resumo["vendas"]["por_forma"], {"DINHEIRO": 900, "PIX": 1200, "DEBITO": 600, "CREDITO": 1800})

    def test_pagamentos_parciais_que_nao_zeram_o_total(self):
        resposta = self.vender(
            [{"produto_id": self.lata.id, "quantidade": 10}],
            [{"forma": "CREDITO", "valor_aplicado_centavos": 1000}, {"forma": "CREDITO", "valor_aplicado_centavos": 1000}],
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "pagamento_divergente")

    def test_todas_as_formas_de_pagamento_na_mesma_venda(self):
        # 3 latas = 1350: sem limite de quantidade de formas, cada uma uma vez.
        resposta = self.vender(
            [{"produto_id": self.lata.id, "quantidade": 3}],
            [{"forma": "PIX", "valor_aplicado_centavos": 500}, {"forma": "DEBITO", "valor_aplicado_centavos": 300},
             {"forma": "CREDITO", "valor_aplicado_centavos": 250},
             {"forma": "DINHEIRO", "valor_aplicado_centavos": 300, "valor_recebido_centavos": 500}],
        )
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(len(resposta.data["pagamentos"]), 4)
        self.assertEqual(resposta.data["troco_centavos"], 200)

    def test_tres_formas_de_pagamento(self):
        resposta = self.vender(
            [{"produto_id": self.lata.id, "quantidade": 2}],
            [{"forma": "PIX", "valor_aplicado_centavos": 300}, {"forma": "DEBITO", "valor_aplicado_centavos": 300},
             {"forma": "DINHEIRO", "valor_aplicado_centavos": 300, "valor_recebido_centavos": 500}],
        )
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(resposta.data["troco_centavos"], 200)

    def test_troco_em_dinheiro(self):
        resposta = self.venda_simples(2, forma="DINHEIRO", valor_aplicado_centavos=900, valor_recebido_centavos=2000)
        self.assertEqual(resposta.status_code, 201)
        self.assertEqual(resposta.data["troco_centavos"], 1100)

    def test_dinheiro_sem_valor_recebido_assume_valor_exato(self):
        resposta = self.venda_simples(2, forma="DINHEIRO", valor_aplicado_centavos=900)
        self.assertEqual(resposta.status_code, 201)
        self.assertEqual(resposta.data["pagamentos"][0]["valor_recebido_centavos"], 900)
        self.assertEqual(resposta.data["troco_centavos"], 0)

    def test_dinheiro_recebido_menor_que_aplicado(self):
        resposta = self.venda_simples(2, forma="DINHEIRO", valor_aplicado_centavos=900, valor_recebido_centavos=800)
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "valor_recebido_insuficiente")

    def test_valor_recebido_so_em_dinheiro(self):
        resposta = self.venda_simples(2, forma="PIX", valor_aplicado_centavos=900, valor_recebido_centavos=1000)
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "troco_somente_dinheiro")

    def test_estoque_insuficiente_reverte_tudo(self):
        # O 1º item tem estoque; o 2º não. Nada pode ser gravado.
        movimentacoes_antes = MovimentacaoEstoque.objects.count()
        resposta = self.vender(
            [{"produto_id": self.lata.id, "quantidade": 10},
             {"produto_id": self.long_neck.id, "quantidade": 11}],
            [{"forma": "PIX", "valor_aplicado_centavos": 10 * 450 + 11 * 700}],
        )
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "estoque_insuficiente")
        self.assertIn("Cerveja Long Neck", resposta.data["erros"]["itens"][0])
        self.assertFalse(Venda.objects.exists())
        self.assertFalse(ItemVenda.objects.exists())
        self.assertFalse(Pagamento.objects.exists())
        self.assertEqual(MovimentacaoEstoque.objects.count(), movimentacoes_antes)
        self.assertEqual(self.saldo(self.lata), 48)
        self.assertEqual(self.saldo(self.long_neck), 10)

    def test_falha_no_meio_da_gravacao_reverte_tudo(self):
        # Erro inesperado depois de gravar venda e itens: a transação desfaz tudo.
        with mock.patch("apps.vendas.services.aplicar_movimentacao", side_effect=RuntimeError("falha")):
            with self.assertRaises(RuntimeError):
                services.finalizar_venda(
                    usuario=self.atendente, operacao_uid=uid(),
                    itens=[{"produto_id": self.lata.id, "quantidade": 1}],
                    pagamentos=[{"forma": "PIX", "valor_aplicado_centavos": 450}],
                )
        self.assertFalse(Venda.objects.exists())
        self.assertFalse(ItemVenda.objects.exists())
        self.assertEqual(self.saldo(self.lata), 48)

    def test_operacao_uid_repetido_nao_duplica(self):
        operacao = uid()
        primeira = self.vender([{"produto_id": self.lata.id, "quantidade": 2}],
                               [{"forma": "PIX", "valor_aplicado_centavos": 900}], operacao)
        repetida = self.vender([{"produto_id": self.lata.id, "quantidade": 2}],
                               [{"forma": "PIX", "valor_aplicado_centavos": 900}], operacao)
        self.assertEqual(primeira.status_code, 201)
        self.assertEqual(repetida.status_code, 200)
        self.assertEqual(repetida.data["id"], primeira.data["id"])
        self.assertEqual(Venda.objects.count(), 1)
        self.assertEqual(self.saldo(self.lata), 46)

    def test_operacao_uid_de_outro_usuario(self):
        operacao = uid()
        self.vender([{"produto_id": self.lata.id, "quantidade": 1}],
                    [{"forma": "PIX", "valor_aplicado_centavos": 450}], operacao)
        self.autenticar(self.outro_atendente)
        resposta = self.vender([{"produto_id": self.lata.id, "quantidade": 1}],
                               [{"forma": "PIX", "valor_aplicado_centavos": 450}], operacao)
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "operacao_uid_em_uso")

    def test_corrida_com_mesmo_operacao_uid_devolve_a_existente(self):
        operacao = uid()
        venda, criada = services.finalizar_venda(
            usuario=self.atendente, operacao_uid=operacao,
            itens=[{"produto_id": self.lata.id, "quantidade": 1}],
            pagamentos=[{"forma": "PIX", "valor_aplicado_centavos": 450}],
        )
        # Simula a outra requisição: a checagem inicial não viu a venda, mas o índice único barra.
        with mock.patch("apps.vendas.services._venda_existente", side_effect=[None, venda]):
            repetida, criada_de_novo = services.finalizar_venda(
                usuario=self.atendente, operacao_uid=operacao,
                itens=[{"produto_id": self.lata.id, "quantidade": 1}],
                pagamentos=[{"forma": "PIX", "valor_aplicado_centavos": 450}],
            )
        self.assertTrue(criada)
        self.assertFalse(criada_de_novo)
        self.assertEqual(repetida.pk, venda.pk)
        self.assertEqual(Venda.objects.count(), 1)
        self.assertEqual(self.saldo(self.lata), 47)

    def test_sem_caixa_aberto(self):
        Caixa.objects.filter(pk=self.caixa.pk).update(
            status="FECHADO", operador_fechamento=self.atendente, fechado_em=timezone.now()
        )
        resposta = self.venda_simples(1)
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "caixa_nao_aberto")
        self.assertEqual(self.saldo(self.lata), 48)

    def test_produto_inativo_ou_inexistente(self):
        Produto.objects.filter(pk=self.long_neck.pk).update(ativo=False)
        inativo = self.vender([{"produto_id": self.long_neck.id, "quantidade": 1}],
                              [{"forma": "PIX", "valor_aplicado_centavos": 700}])
        self.assertEqual(inativo.status_code, 400)
        self.assertEqual(inativo.data["codigo"], "produto_inativo")
        inexistente = self.vender([{"produto_id": 99999, "quantidade": 1}],
                                  [{"forma": "PIX", "valor_aplicado_centavos": 700}])
        self.assertEqual(inexistente.status_code, 400)
        self.assertEqual(inexistente.data["codigo"], "produto_nao_encontrado")

    def test_total_zero_e_recusado(self):
        Produto.objects.filter(pk=self.lata.pk).update(preco_unitario_centavos=0)
        resposta = self.vender([{"produto_id": self.lata.id, "quantidade": 1}],
                               [{"forma": "PIX", "valor_aplicado_centavos": 1}])
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "total_invalido")

    def test_validacao_de_entrada(self):
        casos = {
            "sem itens": {"operacao_uid": uid(), "itens": [], "pagamentos": [{"forma": "PIX", "valor_aplicado_centavos": 1}]},
            "sem pagamentos": {"operacao_uid": uid(), "itens": [{"produto_id": self.lata.id, "quantidade": 1}], "pagamentos": []},
            "quantidade zero": {"operacao_uid": uid(), "itens": [{"produto_id": self.lata.id, "quantidade": 0}],
                                "pagamentos": [{"forma": "PIX", "valor_aplicado_centavos": 1}]},
            "forma inválida": {"operacao_uid": uid(), "itens": [{"produto_id": self.lata.id, "quantidade": 1}],
                               "pagamentos": [{"forma": "BOLETO", "valor_aplicado_centavos": 450}]},
            "sem operacao_uid": {"itens": [{"produto_id": self.lata.id, "quantidade": 1}],
                                 "pagamentos": [{"forma": "PIX", "valor_aplicado_centavos": 450}]},
        }
        for nome, corpo in casos.items():
            with self.subTest(nome):
                resposta = self.client.post(URL, corpo, format="json")
                self.assertEqual(resposta.status_code, 400)
                self.assertEqual(resposta.data["codigo"], "dados_invalidos")
        self.assertFalse(Venda.objects.exists())

    def test_admin_tambem_vende(self):
        self.autenticar(self.admin)
        self.assertEqual(self.venda_simples(1).status_code, 201)

    def test_sem_token(self):
        self.client.credentials()
        self.assertEqual(self.venda_simples(1).status_code, 401)


class ConsultaVendasTests(BaseVendaTest):
    def test_lista_sem_itens_e_detalhe_com_itens(self):
        venda_id = self.venda_simples(2).data["id"]
        lista = self.client.get(URL)
        self.assertEqual(lista.status_code, 200)
        self.assertEqual(lista.data["count"], 1)
        self.assertNotIn("itens", lista.data["results"][0])
        detalhe = self.client.get(f"{URL}{venda_id}/")
        self.assertEqual(len(detalhe.data["itens"]), 1)
        self.assertEqual(detalhe.data["itens"][0]["produto_nome"], "Cerveja Lata")

    def test_filtros(self):
        primeira = self.venda_simples(1).data["id"]
        self.venda_simples(1)
        self.autenticar(self.admin)
        self.cancelar(primeira)
        self.assertEqual(self.client.get(URL, {"status": "CANCELADA"}).data["count"], 1)
        self.assertEqual(self.client.get(URL, {"caixa": self.caixa.id}).data["count"], 2)
        hoje = timezone.localdate().isoformat()
        self.assertEqual(self.client.get(URL, {"data_inicio": hoje, "data_fim": hoje}).data["count"], 2)
        self.assertEqual(self.client.get(URL, {"data_inicio": "2000-01-01", "data_fim": "2000-01-31"}).data["count"], 0)

    def test_resumo_do_caixa_soma_as_vendas(self):
        self.venda_simples(2, forma="DINHEIRO", valor_aplicado_centavos=900, valor_recebido_centavos=1000)
        self.vender([{"produto_id": self.long_neck.id, "quantidade": 2}],
                    [{"forma": "PIX", "valor_aplicado_centavos": 1000}, {"forma": "CREDITO", "valor_aplicado_centavos": 400}])
        resumo = self.client.get(f"/api/v1/caixas/{self.caixa.id}/resumo/").data
        self.assertEqual(resumo["vendas"]["quantidade"], 2)
        self.assertEqual(resumo["vendas"]["total_centavos"], 2300)
        self.assertEqual(resumo["vendas"]["por_forma"], {"DINHEIRO": 900, "PIX": 1000, "DEBITO": 0, "CREDITO": 400})
        # 10000 inicial + 900 em dinheiro (o troco de 100 já saiu do caixa)
        self.assertEqual(resumo["esperado_por_forma"]["DINHEIRO"], 10900)

    def test_fechamento_usa_as_vendas(self):
        self.venda_simples(2, forma="DINHEIRO", valor_aplicado_centavos=900, valor_recebido_centavos=1000)
        corpo = {"conferencias": [{"forma_pagamento": "DINHEIRO", "valor_conferido_centavos": 10900}]}
        resposta = self.client.post(f"/api/v1/caixas/{self.caixa.id}/fechar/", corpo, format="json")
        dinheiro = next(c for c in resposta.data["caixa"]["conferencias"] if c["forma_pagamento"] == "DINHEIRO")
        self.assertEqual(dinheiro["valor_esperado_centavos"], 10900)
        self.assertEqual(dinheiro["diferenca_centavos"], 0)


class CancelamentoTests(BaseVendaTest):
    def setUp(self):
        super().setUp()
        resposta = self.vender(
            [{"produto_id": self.lata.id, "modo_venda": "CAIXA", "quantidade": 1},
             {"produto_id": self.long_neck.id, "quantidade": 2}],
            [{"forma": "DINHEIRO", "valor_aplicado_centavos": 6800, "valor_recebido_centavos": 7000}],
        )
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.venda_id = resposta.data["id"]

    def test_admin_cancela_gera_estorno_e_restaura_saldo(self):
        self.autenticar(self.admin)
        resposta = self.cancelar(self.venda_id, "Cliente desistiu")
        self.assertEqual(resposta.status_code, 200, resposta.data)
        self.assertEqual(resposta.data["status"], "CANCELADA")
        self.assertEqual(resposta.data["motivo_cancelamento"], "Cliente desistiu")
        self.assertEqual(resposta.data["autorizador_cancelamento"]["id"], self.admin.id)
        self.assertIsNotNone(resposta.data["cancelada_em"])
        self.assertEqual(self.saldo(self.lata), 48)
        self.assertEqual(self.saldo(self.long_neck), 10)

        estornos = MovimentacaoEstoque.objects.filter(tipo="ESTORNO", venda_id=self.venda_id)
        self.assertEqual(sorted(e.quantidade_unidades for e in estornos), [2, 12])
        self.assertTrue(all(e.usuario == self.admin for e in estornos))

    def test_venda_original_e_preservada(self):
        self.autenticar(self.admin)
        self.cancelar(self.venda_id)
        venda = Venda.objects.get(pk=self.venda_id)
        self.assertEqual(venda.total_centavos, 6800)
        self.assertEqual(venda.itens.count(), 2)
        self.assertEqual(venda.pagamentos.count(), 1)
        self.assertEqual(MovimentacaoEstoque.objects.filter(tipo="VENDA", venda=venda).count(), 2)

    def test_atendente_sem_autorizacao_recebe_403(self):
        resposta = self.cancelar(self.venda_id)
        self.assertEqual(resposta.status_code, 403)
        self.assertEqual(resposta.data["codigo"], "autorizacao_obrigatoria")
        self.assertEqual(Venda.objects.get(pk=self.venda_id).status, "FINALIZADA")

    def test_atendente_com_credenciais_de_admin(self):
        resposta = self.cancelar(self.venda_id, autorizador_username="admin", autorizador_senha=SENHA)
        self.assertEqual(resposta.status_code, 200, resposta.data)
        self.assertEqual(resposta.data["autorizador_cancelamento"]["id"], self.admin.id)
        estorno = MovimentacaoEstoque.objects.filter(tipo="ESTORNO").first()
        self.assertEqual(estorno.usuario, self.atendente)  # quem executou
        self.assertNotIn("autorizador_senha", resposta.data)

    def test_credenciais_invalidas_ou_de_atendente(self):
        for username, senha in (("admin", "errada"), ("atendente2", SENHA), ("ninguem", SENHA)):
            with self.subTest(username=username):
                resposta = self.cancelar(self.venda_id, autorizador_username=username, autorizador_senha=senha)
                self.assertEqual(resposta.status_code, 403)
                self.assertEqual(resposta.data["codigo"], "autorizacao_negada")
        self.assertEqual(self.saldo(self.lata), 36)

    def test_admin_inativo_nao_autoriza(self):
        Usuario.objects.create_user("admin2", "Admin Inativo", SENHA, perfil=Usuario.Perfil.ADMINISTRADOR, ativo=False)
        resposta = self.cancelar(self.venda_id, autorizador_username="admin2", autorizador_senha=SENHA)
        self.assertEqual(resposta.status_code, 403)

    def test_nao_cancela_duas_vezes(self):
        self.autenticar(self.admin)
        self.cancelar(self.venda_id)
        resposta = self.cancelar(self.venda_id)
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "venda_ja_cancelada")
        self.assertEqual(self.saldo(self.lata), 48)  # sem estorno em dobro
        self.assertEqual(MovimentacaoEstoque.objects.filter(tipo="ESTORNO").count(), 2)

    def test_motivo_obrigatorio(self):
        self.autenticar(self.admin)
        for motivo in ("", "   "):
            with self.subTest(motivo=repr(motivo)):
                resposta = self.cancelar(self.venda_id, motivo)
                self.assertEqual(resposta.status_code, 400)
                self.assertIn("motivo", resposta.data["erros"])

    def test_cancelamento_aparece_no_resumo_do_caixa(self):
        self.autenticar(self.admin)
        self.cancelar(self.venda_id)
        resumo = self.client.get(f"/api/v1/caixas/{self.caixa.id}/resumo/").data
        self.assertEqual(resumo["vendas"]["quantidade"], 0)
        self.assertEqual(resumo["vendas"]["por_forma"]["DINHEIRO"], 0)
        self.assertEqual(resumo["cancelamentos"], {"quantidade": 1, "total_centavos": 6800})
        self.assertEqual(resumo["esperado_por_forma"]["DINHEIRO"], 10000)

    def test_nao_cancela_venda_de_caixa_fechado(self):
        self.client.post(f"/api/v1/caixas/{self.caixa.id}/fechar/", {"conferencias": []}, format="json")
        self.autenticar(self.admin)
        resposta = self.cancelar(self.venda_id)
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "caixa_fechado")

    def test_nao_cancela_se_faltar_dinheiro_no_caixa(self):
        # Caixa: 10000 inicial + 6800 da venda = 16800; retira 16000 → sobra 800 < 6800.
        self.client.post(f"/api/v1/caixas/{self.caixa.id}/movimentacoes/",
                         {"tipo": "RETIRADA", "valor_centavos": 16000, "motivo": "Cofre"}, format="json")
        self.autenticar(self.admin)
        resposta = self.cancelar(self.venda_id)
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "dinheiro_insuficiente")
        self.assertEqual(Venda.objects.get(pk=self.venda_id).status, "FINALIZADA")

    def test_venda_inexistente(self):
        self.autenticar(self.admin)
        self.assertEqual(self.cancelar(99999).status_code, 404)


class HistoricoProtegidoTests(BaseVendaTest):
    def test_produto_vendido_nao_pode_ser_excluido(self):
        self.venda_simples(1)
        self.autenticar(self.admin)
        resposta = self.client.delete(f"/api/v1/produtos/{self.lata.id}/")
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "produto_com_historico")

    def test_movimentacao_mostra_a_venda(self):
        venda_id = self.venda_simples(1).data["id"]
        self.autenticar(self.admin)
        movs = self.client.get("/api/v1/movimentacoes/", {"tipo": "VENDA"}).data["results"]
        self.assertEqual(movs[0]["venda"], venda_id)


class RestricoesBancoTests(BaseVendaTest):
    def _venda(self, **dados):
        padrao = dict(caixa=self.caixa, atendente=self.atendente, operacao_uid=uid(), total_centavos=450)
        padrao.update(dados)
        padrao.setdefault("subtotal_centavos", padrao["total_centavos"] + padrao.get("desconto_centavos", 0))
        return Venda.objects.create(**padrao)

    def test_venda_cancelada_exige_dados_do_cancelamento(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self._venda(status="CANCELADA")

    def test_subtotal_precisa_bater(self):
        venda = self._venda()
        with self.assertRaises(IntegrityError), transaction.atomic():
            ItemVenda.objects.create(
                venda=venda, produto=self.lata, modo_venda="CAIXA", quantidade=1, unidades_por_caixa_snapshot=12,
                quantidade_unidades_baixadas=12, preco_unitario_centavos_snapshot=450, subtotal_centavos=450,
            )

    def test_unidades_baixadas_precisam_bater_com_o_modo(self):
        venda = self._venda()
        with self.assertRaises(IntegrityError), transaction.atomic():
            ItemVenda.objects.create(
                venda=venda, produto=self.lata, modo_venda="CAIXA", quantidade=1, unidades_por_caixa_snapshot=12,
                quantidade_unidades_baixadas=1, preco_unitario_centavos_snapshot=450, subtotal_centavos=450,
            )

    def test_troco_so_em_dinheiro(self):
        venda = self._venda()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Pagamento.objects.create(venda=venda, forma="PIX", valor_aplicado_centavos=450, troco_centavos=50)

    def test_troco_do_dinheiro_precisa_bater(self):
        venda = self._venda()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Pagamento.objects.create(venda=venda, forma="DINHEIRO", valor_aplicado_centavos=450,
                                     valor_recebido_centavos=500, troco_centavos=0)

    def test_banco_aceita_forma_repetida(self):
        venda = self._venda()
        Pagamento.objects.create(venda=venda, forma="PIX", valor_aplicado_centavos=200)
        Pagamento.objects.create(venda=venda, forma="PIX", valor_aplicado_centavos=250)
        self.assertEqual(venda.pagamentos.count(), 2)

    def test_operacao_uid_unico(self):
        self._venda(operacao_uid="abc")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self._venda(operacao_uid="abc")
