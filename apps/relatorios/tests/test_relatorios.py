import csv
import io
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.core.cache import cache
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.caixa import services as caixa_services
from apps.estoque import services as estoque_services
from apps.produtos.models import Categoria, Produto
from apps.relatorios.csv import reais
from apps.usuarios.models import Usuario
from apps.vendas import services as vendas_services
from apps.vendas.models import Venda

URL = "/api/v1/relatorios/"
BRASILIA = ZoneInfo("America/Sao_Paulo")


def ler_csv(resposta):
    texto = resposta.content.decode("utf-8")
    assert texto.startswith("﻿"), "CSV deve começar com BOM"
    return list(csv.reader(io.StringIO(texto.lstrip("﻿")), delimiter=";"))


class BaseRelatorioTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = Usuario.objects.create_user("admin", "Ana Admin", "Senha-Forte-123",
                                                perfil=Usuario.Perfil.ADMINISTRADOR)
        cls.atendente = Usuario.objects.create_user("atendente", "Beto Atendente", "Senha-Forte-123")
        cls.cervejas = Categoria.objects.create(nome="Cervejas")
        cls.aguas = Categoria.objects.create(nome="Águas")

    def setUp(self):
        cache.clear()
        self.lata = Produto.objects.create(categoria=self.cervejas, codigo_interno="CERV-001", nome="Cerveja Lata",
                                           preco_unitario_centavos=450, unidades_por_caixa=12,
                                           estoque_minimo_unidades=10)
        self.agua = Produto.objects.create(categoria=self.aguas, codigo_interno="AGUA-001", nome="Água",
                                           preco_unitario_centavos=250, estoque_minimo_unidades=50)
        estoque_services.registrar_entrada(produto_id=self.lata.id, usuario=self.admin, quantidade=4, modo="CAIXA")
        estoque_services.registrar_entrada(produto_id=self.agua.id, usuario=self.admin, quantidade=20)
        self.autenticar(self.admin)

    def autenticar(self, usuario):
        token = RefreshToken.for_user(usuario).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def vender(self, itens, pagamentos, usuario=None):
        venda, _ = vendas_services.finalizar_venda(
            usuario=usuario or self.atendente, operacao_uid=str(uuid.uuid4()), itens=itens, pagamentos=pagamentos
        )
        return venda


class PermissaoTests(BaseRelatorioTest):
    def test_somente_admin(self):
        caixa = caixa_services.abrir_caixa(usuario=self.atendente, valor_inicial_centavos=0)
        self.autenticar(self.atendente)
        for url in ("estoque/", "vendas/", f"caixas/{caixa.id}/fechamento/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(URL + url).status_code, 403)
                self.assertEqual(self.client.get(URL + url, {"formato": "csv"}).status_code, 403)

    def test_formato_invalido(self):
        resposta = self.client.get(URL + "estoque/", {"formato": "pdf"})
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("formato", resposta.data["erros"])


class RelatorioEstoqueTests(BaseRelatorioTest):
    def test_totais_e_itens(self):
        resposta = self.client.get(URL + "estoque/")
        self.assertEqual(resposta.status_code, 200)
        dados = resposta.data
        self.assertIsNone(dados["mensagem"])
        self.assertEqual(dados["totais"], {
            "produtos": 2,
            "unidades_em_estoque": 68,
            "valor_em_estoque_centavos": 48 * 450 + 20 * 250,
            "abaixo_do_minimo": 1,
        })
        agua = next(i for i in dados["itens"] if i["codigo_interno"] == "AGUA-001")
        self.assertTrue(agua["abaixo_do_minimo"])
        self.assertEqual(agua["valor_em_estoque_centavos"], 5000)

    def test_ativo_ausente_nao_filtra(self):
        Produto.objects.filter(pk=self.agua.pk).update(ativo=False)
        self.assertEqual(self.client.get(URL + "estoque/").data["totais"]["produtos"], 2)
        self.assertEqual(self.client.get(URL + "estoque/", {"ativo": "true"}).data["totais"]["produtos"], 1)
        self.assertEqual(self.client.get(URL + "estoque/", {"ativo": "false"}).data["totais"]["produtos"], 1)

    def test_filtros(self):
        self.assertEqual(self.client.get(URL + "estoque/", {"abaixo_minimo": "true"}).data["itens"][0]["nome"], "Água")
        self.assertEqual(self.client.get(URL + "estoque/", {"categoria": self.cervejas.id}).data["totais"]["produtos"], 1)
        self.assertEqual(self.client.get(URL + "estoque/", {"busca": "cerv"}).data["totais"]["produtos"], 1)

    def test_vazio_tem_mensagem(self):
        dados = self.client.get(URL + "estoque/", {"busca": "inexistente"}).data
        self.assertEqual(dados["itens"], [])
        self.assertEqual(dados["mensagem"], "Nenhum registro atende aos filtros informados.")

    def test_csv(self):
        resposta = self.client.get(URL + "estoque/", {"formato": "csv"})
        self.assertEqual(resposta.status_code, 200)
        self.assertTrue(resposta["Content-Type"].startswith("text/csv"))
        self.assertIn('attachment; filename="relatorio-estoque-', resposta["Content-Disposition"])
        linhas = ler_csv(resposta)
        self.assertEqual(linhas[0][2], "Produto")
        lata = next(linha for linha in linhas if linha[0] == "CERV-001")
        self.assertEqual(lata[5], "48")
        self.assertEqual(lata[8], "4,50")
        self.assertEqual(lata[9], "216,00")
        self.assertEqual(lata[10], "Sim")


class RelatorioVendasTests(BaseRelatorioTest):
    def setUp(self):
        super().setUp()
        self.caixa = caixa_services.abrir_caixa(usuario=self.atendente, valor_inicial_centavos=10000)
        # Venda 1: 1 caixa de lata (5400) em PIX + dinheiro
        self.v1 = self.vender([{"produto_id": self.lata.id, "modo_venda": "CAIXA", "quantidade": 1}],
                              [{"forma": "PIX", "valor_aplicado_centavos": 4000},
                               {"forma": "DINHEIRO", "valor_aplicado_centavos": 1400, "valor_recebido_centavos": 2000}])
        # Venda 2: 4 águas (1000) em dois cartões
        self.v2 = self.vender([{"produto_id": self.agua.id, "quantidade": 4}],
                              [{"forma": "CREDITO", "valor_aplicado_centavos": 600},
                               {"forma": "CREDITO", "valor_aplicado_centavos": 400}])
        # Venda 3: cancelada
        self.v3 = self.vender([{"produto_id": self.lata.id, "quantidade": 2}],
                              [{"forma": "DEBITO", "valor_aplicado_centavos": 900}])
        vendas_services.cancelar_venda(venda_id=self.v3.id, usuario=self.admin, motivo="Desistiu")

    def test_totais_do_dia(self):
        resposta = self.client.get(URL + "vendas/")
        self.assertEqual(resposta.status_code, 200)
        dados = resposta.data
        hoje = timezone.localdate().isoformat()
        self.assertEqual(dados["periodo"], {"data_inicio": hoje, "data_fim": hoje})
        self.assertEqual(dados["totais"], {
            "vendas_finalizadas": 2, "total_centavos": 6400, "ticket_medio_centavos": 3200,
            "vendas_canceladas": 1, "canceladas_total_centavos": 900,
            "vendas_com_desconto": 0, "descontos_centavos": 0,
        })
        self.assertEqual(dados["por_forma"], {"DINHEIRO": 1400, "PIX": 4000, "DEBITO": 0, "CREDITO": 1000})
        self.assertEqual([p["codigo_interno"] for p in dados["por_produto"]], ["CERV-001", "AGUA-001"])
        self.assertEqual(dados["por_produto"][0]["unidades_vendidas"], 12)
        self.assertEqual(dados["por_dia"], [{"data": hoje, "quantidade": 2, "total_centavos": 6400}])
        self.assertEqual(len(dados["vendas"]), 3)
        self.assertEqual(dados["vendas"][1]["formas_pagamento"], ["CREDITO"])

    def test_filtros(self):
        so_agua = self.client.get(URL + "vendas/", {"produto": self.agua.id}).data
        self.assertEqual(so_agua["totais"]["vendas_finalizadas"], 1)
        self.assertEqual([p["codigo_interno"] for p in so_agua["por_produto"]], ["AGUA-001"])
        canceladas = self.client.get(URL + "vendas/", {"status": "CANCELADA"}).data
        self.assertEqual([v["id"] for v in canceladas["vendas"]], [self.v3.id])
        self.assertEqual(canceladas["totais"]["vendas_finalizadas"], 2)  # totais não mudam com status
        self.assertEqual(self.client.get(URL + "vendas/", {"atendente": self.admin.id}).data["totais"]["vendas_finalizadas"], 0)

    def test_periodo_usa_fuso_de_brasilia(self):
        # 23:30 do dia 10 em Brasília (02:30 do dia 11 em UTC) conta no dia 10.
        Venda.objects.filter(pk=self.v1.pk).update(realizada_em=datetime(2026, 11, 10, 23, 30, tzinfo=BRASILIA))
        dia_10 = self.client.get(URL + "vendas/", {"data_inicio": "2026-11-10", "data_fim": "2026-11-10"}).data
        self.assertEqual([v["id"] for v in dia_10["vendas"]], [self.v1.id])
        self.assertEqual(dia_10["por_dia"][0]["data"], "2026-11-10")

    def test_periodo_vazio_tem_mensagem(self):
        dados = self.client.get(URL + "vendas/", {"data_inicio": "2000-01-01", "data_fim": "2000-01-31"}).data
        self.assertEqual(dados["vendas"], [])
        self.assertEqual(dados["totais"]["ticket_medio_centavos"], 0)
        self.assertEqual(dados["mensagem"], "Nenhum registro atende aos filtros informados.")

    def test_periodo_invalido(self):
        invertido = self.client.get(URL + "vendas/", {"data_inicio": "2026-11-10", "data_fim": "2026-11-01"})
        self.assertEqual(invertido.status_code, 400)
        self.assertEqual(invertido.data["erros"]["data_fim"], ["A data final não pode ser anterior à data inicial."])
        longo = self.client.get(URL + "vendas/", {"data_inicio": "2024-01-01", "data_fim": "2026-01-01"})
        self.assertEqual(longo.status_code, 400)
        data_errada = self.client.get(URL + "vendas/", {"data_inicio": "2026-13-40"})
        self.assertEqual(data_errada.status_code, 400)

    def test_csv(self):
        resposta = self.client.get(URL + "vendas/", {"formato": "csv"})
        self.assertEqual(resposta.status_code, 200)
        linhas = ler_csv(resposta)
        self.assertEqual(linhas[0][:6], ["Venda", "Data/hora", "Caixa", "Atendente", "Status", "Total (R$)"])
        self.assertEqual(len(linhas), 4)
        primeira = linhas[1]
        self.assertEqual(primeira[3], "Beto Atendente")
        self.assertEqual(primeira[5], "54,00")
        self.assertEqual(primeira[6], "DINHEIRO, PIX")
        self.assertRegex(primeira[1], r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}$")
        cancelada = linhas[3]
        self.assertEqual(cancelada[4], "CANCELADA")
        self.assertEqual(cancelada[8], "Desistiu")


class RelatorioFechamentoTests(BaseRelatorioTest):
    def setUp(self):
        super().setUp()
        self.caixa = caixa_services.abrir_caixa(usuario=self.atendente, valor_inicial_centavos=10000)
        self.vender([{"produto_id": self.agua.id, "quantidade": 4}],
                    [{"forma": "DINHEIRO", "valor_aplicado_centavos": 1000, "valor_recebido_centavos": 2000}])
        caixa_services.registrar_movimentacao(caixa_id=self.caixa.id, usuario=self.atendente,
                                              tipo="RETIRADA", valor_centavos=3000, motivo="Cofre")

    def test_caixa_aberto(self):
        dados = self.client.get(f"{URL}caixas/{self.caixa.id}/fechamento/").data
        dinheiro = next(f for f in dados["formas"] if f["forma_pagamento"] == "DINHEIRO")
        self.assertEqual(dinheiro["esperado_centavos"], 8000)  # 10000 + 1000 − 3000
        self.assertIsNone(dinheiro["conferido_centavos"])
        self.assertIsNone(dados["diferenca_total_centavos"])
        self.assertEqual(dados["resumo"]["caixa"]["status"], "ABERTO")
        self.assertEqual([m["tipo"] for m in dados["movimentacoes"]], ["RETIRADA"])

    def test_caixa_fechado_com_diferenca(self):
        caixa_services.fechar_caixa(caixa_id=self.caixa.id, usuario=self.atendente, conferidos={"DINHEIRO": 7900})
        dados = self.client.get(f"{URL}caixas/{self.caixa.id}/fechamento/").data
        dinheiro = next(f for f in dados["formas"] if f["forma_pagamento"] == "DINHEIRO")
        self.assertEqual(dinheiro["conferido_centavos"], 7900)
        self.assertEqual(dinheiro["diferenca_centavos"], -100)
        self.assertEqual(dados["diferenca_total_centavos"], -100)

        linhas = ler_csv(self.client.get(f"{URL}caixas/{self.caixa.id}/fechamento/", {"formato": "csv"}))
        self.assertEqual(linhas[0], ["Forma de pagamento", "Vendas (R$)", "Esperado (R$)", "Conferido (R$)",
                                     "Diferença (R$)"])
        self.assertEqual(linhas[1], ["DINHEIRO", "10,00", "80,00", "79,00", "-1,00"])

    def test_caixa_inexistente(self):
        self.assertEqual(self.client.get(f"{URL}caixas/9999/fechamento/").status_code, 404)


class CsvSegurancaTests(BaseRelatorioTest):
    def test_injecao_de_formula_e_neutralizada(self):
        Produto.objects.filter(pk=self.agua.pk).update(nome='=HYPERLINK("http://malicioso","clique")')
        linhas = ler_csv(self.client.get(URL + "estoque/", {"formato": "csv"}))
        agua = next(linha for linha in linhas if linha[0] == "AGUA-001")
        self.assertTrue(agua[2].startswith("'="))

    def test_formatacao_de_reais(self):
        self.assertEqual(reais(4750), "47,50")
        self.assertEqual(reais(5), "0,05")
        self.assertEqual(reais(-100), "-1,00")
        self.assertEqual(reais(0), "0,00")
        self.assertEqual(reais(None), "")

    def test_data_padrao_considera_dia_local(self):
        self.assertEqual(
            self.client.get(URL + "vendas/").data["periodo"]["data_inicio"], timezone.localdate().isoformat()
        )
        ontem = (timezone.localdate() - timedelta(days=1)).isoformat()
        self.assertEqual(self.client.get(URL + "vendas/", {"data_fim": ontem}).data["periodo"]["data_inicio"], ontem)
