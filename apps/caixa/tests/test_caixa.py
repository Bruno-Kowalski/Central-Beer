from unittest import mock

from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.caixa import selectors, services
from apps.caixa.models import Caixa, ConferenciaCaixa, MovimentacaoCaixa
from apps.caixa.selectors import TotaisVendas
from apps.core.exceptions import ConflitoError
from apps.usuarios.models import Usuario

URL = "/api/v1/caixas/"


class BaseCaixaTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = Usuario.objects.create_user(
            "admin", "Ana Admin", "Senha-Forte-123", perfil=Usuario.Perfil.ADMINISTRADOR
        )
        cls.atendente = Usuario.objects.create_user("atendente", "Beto Atendente", "Senha-Forte-123")

    def setUp(self):
        cache.clear()
        self.autenticar(self.atendente)

    def autenticar(self, usuario):
        if usuario is None:
            self.client.credentials()
            return
        token = RefreshToken.for_user(usuario).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def abrir(self, valor=10000):
        return self.client.post(f"{URL}abrir/", {"valor_inicial_centavos": valor}, format="json")

    def movimentar(self, caixa_id, tipo, valor, motivo="Motivo"):
        return self.client.post(
            f"{URL}{caixa_id}/movimentacoes/",
            {"tipo": tipo, "valor_centavos": valor, "motivo": motivo},
            format="json",
        )

    def fechar(self, caixa_id, **conferidos):
        corpo = {"conferencias": [{"forma_pagamento": f, "valor_conferido_centavos": v} for f, v in conferidos.items()]}
        return self.client.post(f"{URL}{caixa_id}/fechar/", corpo, format="json")


class AberturaTests(BaseCaixaTest):
    def test_atendente_abre_caixa(self):
        resposta = self.abrir(10000)
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(resposta.data["status"], "ABERTO")
        self.assertEqual(resposta.data["valor_inicial_centavos"], 10000)
        self.assertEqual(resposta.data["operador_abertura"], {"id": self.atendente.id, "nome": "Beto Atendente"})
        self.assertIsNone(resposta.data["fechado_em"])
        self.assertEqual(resposta.data["conferencias"], [])

    def test_valor_inicial_zero_e_permitido(self):
        self.assertEqual(self.abrir(0).status_code, 201)

    def test_valor_inicial_invalido(self):
        for valor in (-1, 10.5, "abc"):
            with self.subTest(valor=valor):
                resposta = self.abrir(valor)
                self.assertEqual(resposta.status_code, 400)
                self.assertIn("valor_inicial_centavos", resposta.data["erros"])
        self.assertFalse(Caixa.objects.exists())

    def test_nao_abre_dois_caixas(self):
        self.abrir()
        self.autenticar(self.admin)
        resposta = self.abrir()
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "caixa_ja_aberto")
        self.assertEqual(Caixa.objects.count(), 1)

    def test_abre_novo_caixa_depois_de_fechar(self):
        caixa_id = self.abrir().data["id"]
        self.fechar(caixa_id, DINHEIRO=10000)
        self.assertEqual(self.abrir().status_code, 201)
        self.assertEqual(Caixa.objects.filter(status="ABERTO").count(), 1)

    def test_banco_barra_dois_caixas_abertos(self):
        self.abrir()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Caixa.objects.create(operador_abertura=self.admin, valor_inicial_centavos=0)

    def test_service_converte_corrida_em_conflito(self):
        # Simula a corrida: a checagem prévia não vê o outro caixa, mas o índice único barra.
        Caixa.objects.create(operador_abertura=self.admin, valor_inicial_centavos=0)
        with mock.patch("apps.caixa.services.Caixa.objects.filter") as filtro:
            filtro.return_value.exists.return_value = False
            with self.assertRaises(ConflitoError):
                services.abrir_caixa(usuario=self.atendente, valor_inicial_centavos=0)

    def test_sem_token_nao_abre(self):
        self.autenticar(None)
        self.assertEqual(self.abrir().status_code, 401)


class ConsultaTests(BaseCaixaTest):
    def test_atual_sem_caixa_aberto_retorna_404(self):
        resposta = self.client.get(f"{URL}atual/")
        self.assertEqual(resposta.status_code, 404)
        self.assertEqual(resposta.data["detail"], "Nenhum caixa aberto no momento.")

    def test_atual_devolve_o_caixa_aberto(self):
        caixa_id = self.abrir().data["id"]
        resposta = self.client.get(f"{URL}atual/")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["id"], caixa_id)

    def test_lista_e_filtro_por_status(self):
        primeiro = self.abrir().data["id"]
        self.fechar(primeiro, DINHEIRO=10000)
        self.abrir()
        self.assertEqual(self.client.get(URL).data["count"], 2)
        fechados = self.client.get(URL, {"status": "FECHADO"}).data["results"]
        self.assertEqual([c["id"] for c in fechados], [primeiro])

    def test_detalhe_inexistente(self):
        self.assertEqual(self.client.get(f"{URL}9999/").status_code, 404)


class MovimentacaoTests(BaseCaixaTest):
    def setUp(self):
        super().setUp()
        self.caixa_id = self.abrir(10000).data["id"]

    def test_reforco_e_retirada(self):
        reforco = self.movimentar(self.caixa_id, "REFORCO", 5000, "Troco extra")
        self.assertEqual(reforco.status_code, 201, reforco.data)
        self.assertEqual(reforco.data["usuario"]["id"], self.atendente.id)
        retirada = self.movimentar(self.caixa_id, "RETIRADA", 12000, "Depósito no cofre")
        self.assertEqual(retirada.status_code, 201)
        resumo = self.client.get(f"{URL}{self.caixa_id}/resumo/").data
        self.assertEqual(resumo["reforcos_centavos"], 5000)
        self.assertEqual(resumo["retiradas_centavos"], 12000)
        self.assertEqual(resumo["esperado_por_forma"]["DINHEIRO"], 3000)

    def test_lista_movimentacoes_do_caixa(self):
        self.movimentar(self.caixa_id, "REFORCO", 100)
        self.movimentar(self.caixa_id, "RETIRADA", 50)
        resposta = self.client.get(f"{URL}{self.caixa_id}/movimentacoes/")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual([m["tipo"] for m in resposta.data], ["RETIRADA", "REFORCO"])

    def test_retirada_sem_motivo_falha(self):
        for motivo in ("", "   "):
            with self.subTest(motivo=repr(motivo)):
                resposta = self.movimentar(self.caixa_id, "RETIRADA", 100, motivo)
                self.assertEqual(resposta.status_code, 400)
                self.assertEqual(resposta.data["erros"]["motivo"], ["Informe o motivo."])
        self.assertFalse(MovimentacaoCaixa.objects.exists())

    def test_valor_deve_ser_positivo(self):
        for valor in (0, -100):
            with self.subTest(valor=valor):
                self.assertEqual(self.movimentar(self.caixa_id, "REFORCO", valor).status_code, 400)

    def test_tipo_invalido(self):
        self.assertEqual(self.movimentar(self.caixa_id, "VENDA", 100).status_code, 400)

    def test_retirada_nao_deixa_dinheiro_negativo(self):
        resposta = self.movimentar(self.caixa_id, "RETIRADA", 10001)
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "dinheiro_insuficiente")
        self.assertEqual(self.movimentar(self.caixa_id, "RETIRADA", 10000).status_code, 201)
        self.assertEqual(self.movimentar(self.caixa_id, "RETIRADA", 1).status_code, 400)

    def test_retirada_considera_vendas_em_dinheiro(self):
        vendas = TotaisVendas(quantidade=1, total_centavos=4750)
        vendas.por_forma["DINHEIRO"] = 4750
        with mock.patch("apps.caixa.selectors.totais_vendas", return_value=vendas):
            self.assertEqual(self.movimentar(self.caixa_id, "RETIRADA", 14750).status_code, 201)

    def test_caixa_fechado_nao_aceita_movimentacao(self):
        self.fechar(self.caixa_id, DINHEIRO=10000)
        resposta = self.movimentar(self.caixa_id, "REFORCO", 100)
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "caixa_fechado")

    def test_caixa_inexistente(self):
        self.assertEqual(self.movimentar(9999, "REFORCO", 100).status_code, 404)

    def test_banco_exige_motivo(self):
        caixa = Caixa.objects.get(pk=self.caixa_id)
        with self.assertRaises(IntegrityError), transaction.atomic():
            MovimentacaoCaixa.objects.create(
                caixa=caixa, usuario=self.admin, tipo="REFORCO", valor_centavos=1, motivo=""
            )


class ResumoTests(BaseCaixaTest):
    def setUp(self):
        super().setUp()
        self.caixa_id = self.abrir(10000).data["id"]

    def test_resumo_sem_vendas(self):
        resposta = self.client.get(f"{URL}{self.caixa_id}/resumo/")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["valor_inicial_centavos"], 10000)
        self.assertEqual(resposta.data["vendas"], {
            "quantidade": 0, "total_centavos": 0,
            "por_forma": {"DINHEIRO": 0, "PIX": 0, "DEBITO": 0, "CREDITO": 0},
        })
        self.assertEqual(resposta.data["cancelamentos"], {"quantidade": 0, "total_centavos": 0})
        self.assertEqual(
            resposta.data["esperado_por_forma"], {"DINHEIRO": 10000, "PIX": 0, "DEBITO": 0, "CREDITO": 0}
        )
        self.assertEqual(resposta.data["caixa"]["id"], self.caixa_id)

    def test_formula_do_esperado_com_vendas(self):
        self.movimentar(self.caixa_id, "REFORCO", 2000)
        self.movimentar(self.caixa_id, "RETIRADA", 3000)
        vendas = TotaisVendas(quantidade=3, total_centavos=20750, cancelamentos_quantidade=1,
                              cancelamentos_total_centavos=900)
        vendas.por_forma.update({"DINHEIRO": 4750, "PIX": 8000, "CREDITO": 8000})
        with mock.patch("apps.caixa.selectors.totais_vendas", return_value=vendas):
            dados = self.client.get(f"{URL}{self.caixa_id}/resumo/").data
        # 10000 inicial + 4750 vendas em dinheiro + 2000 reforço − 3000 retirada
        self.assertEqual(dados["esperado_por_forma"], {"DINHEIRO": 13750, "PIX": 8000, "DEBITO": 0, "CREDITO": 8000})
        self.assertEqual(dados["cancelamentos"], {"quantidade": 1, "total_centavos": 900})


class FechamentoTests(BaseCaixaTest):
    def setUp(self):
        super().setUp()
        self.caixa_id = self.abrir(10000).data["id"]
        self.movimentar(self.caixa_id, "RETIRADA", 2000)  # dinheiro esperado: 8000

    def test_fechamento_calcula_diferenca(self):
        resposta = self.fechar(self.caixa_id, DINHEIRO=7500, PIX=0)
        self.assertEqual(resposta.status_code, 200, resposta.data)
        caixa = resposta.data["caixa"]
        self.assertEqual(caixa["status"], "FECHADO")
        self.assertEqual(caixa["operador_fechamento"]["id"], self.atendente.id)
        self.assertIsNotNone(caixa["fechado_em"])
        conferencias = {c["forma_pagamento"]: c for c in caixa["conferencias"]}
        self.assertEqual(set(conferencias), {"DINHEIRO", "PIX", "DEBITO", "CREDITO"})
        self.assertEqual(conferencias["DINHEIRO"]["valor_esperado_centavos"], 8000)
        self.assertEqual(conferencias["DINHEIRO"]["valor_conferido_centavos"], 7500)
        self.assertEqual(conferencias["DINHEIRO"]["diferenca_centavos"], -500)  # falta de R$ 5,00
        self.assertEqual(conferencias["CREDITO"]["diferenca_centavos"], 0)

    def test_sobra_gera_diferenca_positiva(self):
        vendas = TotaisVendas(quantidade=1, total_centavos=3000)
        vendas.por_forma["PIX"] = 3000
        with mock.patch("apps.caixa.selectors.totais_vendas", return_value=vendas):
            resposta = self.fechar(self.caixa_id, DINHEIRO=8100, PIX=3000)
        conferencias = {c["forma_pagamento"]: c for c in resposta.data["caixa"]["conferencias"]}
        self.assertEqual(conferencias["DINHEIRO"]["diferenca_centavos"], 100)
        self.assertEqual(conferencias["PIX"]["valor_esperado_centavos"], 3000)
        self.assertEqual(conferencias["PIX"]["diferenca_centavos"], 0)

    def test_forma_nao_informada_conta_como_zero(self):
        self.fechar(self.caixa_id)
        dinheiro = ConferenciaCaixa.objects.get(caixa_id=self.caixa_id, forma_pagamento="DINHEIRO")
        self.assertEqual(dinheiro.valor_conferido_centavos, 0)
        self.assertEqual(dinheiro.diferenca_centavos, -8000)

    def test_forma_repetida_ou_invalida(self):
        repetida = self.client.post(f"{URL}{self.caixa_id}/fechar/", {"conferencias": [
            {"forma_pagamento": "PIX", "valor_conferido_centavos": 1},
            {"forma_pagamento": "PIX", "valor_conferido_centavos": 2},
        ]}, format="json")
        self.assertEqual(repetida.status_code, 400)
        self.assertIn("conferencias", repetida.data["erros"])
        invalida = self.fechar(self.caixa_id, BOLETO=100)
        self.assertEqual(invalida.status_code, 400)
        negativo = self.fechar(self.caixa_id, DINHEIRO=-1)
        self.assertEqual(negativo.status_code, 400)
        self.assertEqual(Caixa.objects.get(pk=self.caixa_id).status, "ABERTO")

    def test_nao_fecha_duas_vezes(self):
        self.fechar(self.caixa_id, DINHEIRO=8000)
        resposta = self.fechar(self.caixa_id, DINHEIRO=8000)
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "caixa_fechado")
        self.assertEqual(ConferenciaCaixa.objects.filter(caixa_id=self.caixa_id).count(), 4)

    def test_admin_tambem_fecha(self):
        self.autenticar(self.admin)
        self.assertEqual(self.fechar(self.caixa_id, DINHEIRO=8000).status_code, 200)

    def test_atual_retorna_404_depois_de_fechar(self):
        self.fechar(self.caixa_id, DINHEIRO=8000)
        self.assertEqual(self.client.get(f"{URL}atual/").status_code, 404)


class RestricoesBancoTests(BaseCaixaTest):
    def test_caixa_fechado_exige_dados_de_fechamento(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Caixa.objects.create(operador_abertura=self.admin, valor_inicial_centavos=0, status="FECHADO")

    def test_diferenca_precisa_bater(self):
        caixa = Caixa.objects.create(
            operador_abertura=self.admin, valor_inicial_centavos=0, status="FECHADO",
            operador_fechamento=self.admin, fechado_em=timezone.now(),
        )
        with self.assertRaises(IntegrityError), transaction.atomic():
            ConferenciaCaixa.objects.create(
                caixa=caixa, forma_pagamento="PIX", valor_esperado_centavos=100,
                valor_conferido_centavos=50, diferenca_centavos=0,
            )

    def test_bloquear_caixa_aberto_sem_caixa(self):
        from apps.core.exceptions import RegraNegocioError

        with self.assertRaises(RegraNegocioError) as ctx, transaction.atomic():
            services.bloquear_caixa_aberto()
        self.assertEqual(ctx.exception.codigo, "caixa_nao_aberto")
        self.assertIsNone(selectors.caixa_aberto())
