"""Desconto sobre o total da venda, autorizado por administrador."""

from unittest import mock

from django.core import signing
from django.db import IntegrityError, transaction

from apps.integracoes import focus_nfe
from apps.vendas import services
from apps.vendas.models import Venda
from apps.vendas.tests.test_vendas import SENHA, BaseVendaTest, uid

URL_AUTORIZAR = "/api/v1/vendas/autorizar-desconto/"


class BaseDescontoTest(BaseVendaTest):
    def autorizar(self, tipo="VALOR", valor=500, motivo="Cliente fiel", **credenciais):
        return self.client.post(URL_AUTORIZAR, {"tipo": tipo, "valor": valor, "motivo": motivo, **credenciais},
                                format="json")

    def autorizar_como_atendente(self, **desconto):
        resposta = self.autorizar(**desconto, autorizador_username="admin", autorizador_senha=SENHA)
        self.assertEqual(resposta.status_code, 200, resposta.data)
        return resposta.data["autorizacao"]

    def vender_com_desconto(self, desconto, quantidade=4, pagamento=None):
        """quantidade latas (R$ 4,50 cada) com o desconto; paga o total informado em `pagamento` (PIX)."""
        corpo = {
            "operacao_uid": uid(),
            "itens": [{"produto_id": self.lata.id, "quantidade": quantidade}],
            "pagamentos": [{"forma": "PIX", "valor_aplicado_centavos": pagamento}],
            "desconto": desconto,
        }
        return self.client.post("/api/v1/vendas/", corpo, format="json")


class AutorizarDescontoTests(BaseDescontoTest):
    def test_atendente_com_senha_do_admin_recebe_autorizacao(self):
        resposta = self.autorizar(autorizador_username="admin", autorizador_senha=SENHA)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["autorizador"]["nome"], self.admin.nome)
        self.assertEqual(resposta.data["validade_segundos"], 15 * 60)
        self.assertNotIn(SENHA, str(resposta.data))

    def test_senha_errada_ou_sem_credenciais_e_negado(self):
        self.assertEqual(self.autorizar(autorizador_username="admin", autorizador_senha="errada").status_code, 403)
        resposta = self.autorizar()
        self.assertEqual(resposta.status_code, 403)
        self.assertEqual(resposta.data["codigo"], "autorizacao_obrigatoria")

    def test_outro_atendente_nao_autoriza(self):
        resposta = self.autorizar(autorizador_username="atendente2", autorizador_senha=SENHA)
        self.assertEqual(resposta.status_code, 403)

    def test_admin_logado_autoriza_sem_senha(self):
        self.autenticar(self.admin)
        resposta = self.autorizar()
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["autorizador"]["id"], self.admin.id)

    def test_validacoes_do_desconto(self):
        self.autenticar(self.admin)
        casos = [
            ({"motivo": ""}, "motivo"),
            ({"valor": 0}, "valor"),
            ({"tipo": "PERCENTUAL", "valor": 10000}, "desconto"),
            ({"tipo": "BRINDE"}, "tipo"),
        ]
        for dados, campo in casos:
            with self.subTest(dados=dados):
                resposta = self.autorizar(**dados)
                self.assertEqual(resposta.status_code, 400)
                self.assertIn(campo, resposta.data["erros"])

    def test_tentativas_sao_limitadas(self):
        for _ in range(10):
            self.autorizar(autorizador_username="admin", autorizador_senha="errada")
        self.assertEqual(self.autorizar(autorizador_username="admin", autorizador_senha="errada").status_code, 429)

    def test_exige_login(self):
        self.client.credentials()
        self.assertEqual(self.autorizar().status_code, 401)


class FinalizarComDescontoTests(BaseDescontoTest):
    def test_desconto_em_reais(self):
        autorizacao = self.autorizar_como_atendente(valor=300)
        desconto = {"tipo": "VALOR", "valor": 300, "motivo": "Cliente fiel", "autorizacao": autorizacao}
        resposta = self.vender_com_desconto(desconto, pagamento=1800 - 300)
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(
            (resposta.data["subtotal_centavos"], resposta.data["desconto_centavos"], resposta.data["total_centavos"]),
            (1800, 300, 1500),
        )
        self.assertEqual(resposta.data["autorizador_desconto"]["id"], self.admin.id)
        self.assertEqual(resposta.data["motivo_desconto"], "Cliente fiel")

    def test_desconto_percentual_arredonda_ao_centavo(self):
        # 3 latas = 1350; 7,5% = 101,25 → 101 centavos
        autorizacao = self.autorizar_como_atendente(tipo="PERCENTUAL", valor=750)
        desconto = {"tipo": "PERCENTUAL", "valor": 750, "motivo": "Cliente fiel", "autorizacao": autorizacao}
        resposta = self.vender_com_desconto(desconto, quantidade=3, pagamento=1350 - 101)
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(resposta.data["desconto_centavos"], 101)
        self.assertEqual(resposta.data["total_centavos"], 1249)

    def test_pagamentos_precisam_somar_o_total_com_desconto(self):
        autorizacao = self.autorizar_como_atendente(valor=300)
        desconto = {"tipo": "VALOR", "valor": 300, "motivo": "Cliente fiel", "autorizacao": autorizacao}
        resposta = self.vender_com_desconto(desconto, pagamento=1800)  # pagou o subtotal, sem o desconto
        self.assertEqual(resposta.status_code, 400)
        self.assertFalse(Venda.objects.exists())

    def test_desconto_sem_autorizacao_valida_e_negado(self):
        for autorizacao in ["", "inventada", signing.dumps({"u": 1}, salt="outro-salt")]:
            with self.subTest(autorizacao=autorizacao):
                desconto = {"tipo": "VALOR", "valor": 300, "motivo": "Cliente fiel", "autorizacao": autorizacao}
                resposta = self.vender_com_desconto(desconto, pagamento=1500)
                self.assertIn(resposta.status_code, (400, 403))
        self.assertFalse(Venda.objects.exists())

    def test_alterar_o_desconto_depois_de_autorizado_invalida(self):
        autorizacao = self.autorizar_como_atendente(valor=300)
        for alterado in [{"valor": 900}, {"tipo": "PERCENTUAL"}, {"motivo": "Outro motivo"}]:
            with self.subTest(alterado=alterado):
                desconto = {"tipo": "VALOR", "valor": 300, "motivo": "Cliente fiel", "autorizacao": autorizacao,
                            **alterado}
                resposta = self.vender_com_desconto(desconto, pagamento=1800 - desconto["valor"])
                self.assertEqual(resposta.status_code, 403)
                self.assertEqual(resposta.data["codigo"], "autorizacao_desconto_invalida")

    def test_autorizacao_de_outro_atendente_nao_serve(self):
        autorizacao = self.autorizar_como_atendente(valor=300)
        self.autenticar(self.outro_atendente)
        desconto = {"tipo": "VALOR", "valor": 300, "motivo": "Cliente fiel", "autorizacao": autorizacao}
        self.assertEqual(self.vender_com_desconto(desconto, pagamento=1500).status_code, 403)

    def test_autorizacao_expirada(self):
        autorizacao = self.autorizar_como_atendente(valor=300)
        desconto = {"tipo": "VALOR", "valor": 300, "motivo": "Cliente fiel", "autorizacao": autorizacao}
        with mock.patch.object(services, "VALIDADE_AUTORIZACAO_DESCONTO", -1):
            resposta = self.vender_com_desconto(desconto, pagamento=1500)
        self.assertEqual(resposta.status_code, 403)
        self.assertEqual(resposta.data["codigo"], "autorizacao_desconto_expirada")

    def test_admin_inativado_depois_de_autorizar(self):
        autorizacao = self.autorizar_como_atendente(valor=300)
        self.admin.ativo = False
        self.admin.save(update_fields=["ativo"])
        desconto = {"tipo": "VALOR", "valor": 300, "motivo": "Cliente fiel", "autorizacao": autorizacao}
        self.assertEqual(self.vender_com_desconto(desconto, pagamento=1500).status_code, 403)

    def test_desconto_nao_pode_zerar_a_venda(self):
        autorizacao = self.autorizar_como_atendente(valor=1800)
        desconto = {"tipo": "VALOR", "valor": 1800, "motivo": "Cliente fiel", "autorizacao": autorizacao}
        resposta = self.vender_com_desconto(desconto, pagamento=1)
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "desconto_invalido")

    def test_caixa_e_relatorio_refletem_o_total_com_desconto(self):
        autorizacao = self.autorizar_como_atendente(valor=300)
        desconto = {"tipo": "VALOR", "valor": 300, "motivo": "Cliente fiel", "autorizacao": autorizacao}
        self.vender_com_desconto(desconto, pagamento=1500)
        resumo = self.client.get(f"/api/v1/caixas/{self.caixa.id}/resumo/").data
        self.assertEqual(resumo["vendas"]["total_centavos"], 1500)
        self.autenticar(self.admin)
        totais = self.client.get("/api/v1/relatorios/vendas/").data["totais"]
        self.assertEqual((totais["vendas_com_desconto"], totais["descontos_centavos"]), (1, 300))

    def test_cancelamento_devolve_o_valor_pago(self):
        autorizacao = self.autorizar_como_atendente(valor=300)
        desconto = {"tipo": "VALOR", "valor": 300, "motivo": "Cliente fiel", "autorizacao": autorizacao}
        venda_id = self.vender_com_desconto(desconto, pagamento=1500).data["id"]
        self.autenticar(self.admin)
        self.assertEqual(self.cancelar(venda_id).status_code, 200)
        resumo = self.client.get(f"/api/v1/caixas/{self.caixa.id}/resumo/").data
        self.assertEqual(resumo["cancelamentos"]["total_centavos"], 1500)


class RestricoesDoDescontoNoBancoTests(BaseDescontoTest):
    def _venda(self, **dados):
        padrao = dict(caixa=self.caixa, atendente=self.atendente, operacao_uid=uid(),
                      subtotal_centavos=1000, desconto_centavos=0, total_centavos=1000)
        padrao.update(dados)
        return Venda.objects.create(**padrao)

    def test_total_precisa_ser_subtotal_menos_desconto(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self._venda(desconto_centavos=100, total_centavos=1000, autorizador_desconto=self.admin, motivo_desconto="x")

    def test_desconto_exige_autorizador_e_motivo(self):
        for extra in [{}, {"autorizador_desconto": self.admin}, {"motivo_desconto": "x"},
                      {"autorizador_desconto": self.admin, "motivo_desconto": ""}]:
            with self.subTest(extra=extra), self.assertRaises(IntegrityError), transaction.atomic():
                self._venda(desconto_centavos=100, total_centavos=900, **extra)

    def test_venda_sem_desconto_nao_tem_autorizador(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self._venda(autorizador_desconto=self.admin)


class RateioNaNfceTests(BaseDescontoTest):
    def test_rateio_proporcional_fecha_o_centavo(self):
        self.assertEqual(focus_nfe.ratear_desconto(100, [1000, 2000]), [33, 67])
        self.assertEqual(focus_nfe.ratear_desconto(10, [1, 1, 1000]), [0, 0, 10])
        self.assertEqual(sum(focus_nfe.ratear_desconto(299, [450, 450, 700])), 299)
        self.assertEqual(focus_nfe.ratear_desconto(0, [500]), [0])
        self.assertEqual(focus_nfe.ratear_desconto(999, [100, 200]), [100, 200])  # nunca passa do total

    def test_rateio_nunca_passa_do_valor_do_item(self):
        partes = focus_nfe.ratear_desconto(1500, [1, 1, 1, 1600])
        self.assertEqual(sum(partes), 1500)
        self.assertTrue(all(p <= v for p, v in zip(partes, [1, 1, 1, 1600], strict=True)))

    def test_nfce_leva_o_desconto_por_item(self):
        for produto in (self.lata, self.long_neck):
            produto.ncm = "22030000"
            produto.save(update_fields=["ncm"])
        autorizacao = self.autorizar_como_atendente(valor=500)
        corpo = {
            "operacao_uid": uid(),
            "itens": [{"produto_id": self.lata.id, "quantidade": 2}, {"produto_id": self.long_neck.id, "quantidade": 1}],
            "pagamentos": [{"forma": "PIX", "valor_aplicado_centavos": 900 + 700 - 500}],
            "desconto": {"tipo": "VALOR", "valor": 500, "motivo": "Cliente fiel", "autorizacao": autorizacao},
        }
        venda = Venda.objects.get(pk=self.client.post("/api/v1/vendas/", corpo, format="json").data["id"])
        dados = focus_nfe.montar_nfce(venda, cnpj_emitente="12345678000195", ambiente="producao")
        descontos = [i.get("valor_desconto") for i in dados["items"]]
        self.assertEqual(descontos, ["2.81", "2.19"])  # 900/1600 e 700/1600 de R$ 5,00
        self.assertEqual(dados["formas_pagamento"], [{"forma_pagamento": "17", "valor_pagamento": "11.00"}])
