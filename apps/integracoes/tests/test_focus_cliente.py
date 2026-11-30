"""Cliente HTTP da Focus NFe (sem rede: a sessão do requests é substituída) e montagem da NFC-e."""

import requests
from django.test import SimpleTestCase, TestCase, override_settings

from apps.caixa.models import Caixa
from apps.estoque import services as estoque_services
from apps.integracoes import focus_nfe
from apps.integracoes.focus_nfe import ClienteFocusNfe, FocusIndisponivelError, ProvedorSimulado
from apps.produtos.models import Categoria, Produto
from apps.usuarios.models import Usuario
from apps.vendas import services as vendas_services

TOKEN = "token-secreto-de-teste"


class RespostaFalsa:
    def __init__(self, status_code, corpo=None, json_invalido=False):
        self.status_code = status_code
        self._corpo = corpo if corpo is not None else {}
        self._json_invalido = json_invalido

    def json(self):
        if self._json_invalido:
            raise ValueError("não é JSON")
        return self._corpo


class SessaoFalsa:
    """Registra as chamadas e devolve respostas (ou levanta exceções) na ordem configurada."""

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.chamadas = []

    def request(self, metodo, url, **kwargs):
        self.chamadas.append({"metodo": metodo, "url": url, **kwargs})
        resposta = self.respostas.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta


def cliente(*respostas, modo="homologacao"):
    sessao = SessaoFalsa(*respostas)
    return ClienteFocusNfe(modo=modo, token=TOKEN, timeout_conexao=3, timeout_leitura=20, sessao=sessao), sessao


class ClienteFocusNfeTests(SimpleTestCase):
    def test_emissao_autorizada_usa_basic_auth_ref_e_timeouts(self):
        api, sessao = cliente(RespostaFalsa(201, {
            "status": "autorizado", "chave_nfe": "NFe53261100000000000000650010000000011000000019",
            "numero": 1, "serie": 1, "mensagem_sefaz": "Autorizado o uso da NF-e",
            "caminho_danfe": "/arquivos/danfe.html", "qrcode_url": "https://sefaz.exemplo/qr",
        }))
        resposta = api.emitir_nfce("ref-1", {"items": []})

        chamada = sessao.chamadas[0]
        self.assertEqual(chamada["metodo"], "POST")
        self.assertEqual(chamada["url"], "https://homologacao.focusnfe.com.br/v2/nfce")
        self.assertEqual(chamada["params"], {"ref": "ref-1"})
        self.assertEqual(chamada["auth"], (TOKEN, ""))
        self.assertEqual(chamada["timeout"], (3, 20))
        self.assertEqual(chamada["json"], {"items": []})
        self.assertEqual(resposta.status, "autorizado")
        self.assertEqual(resposta.chave, "53261100000000000000650010000000011000000019")
        self.assertEqual((resposta.numero, resposta.serie), ("1", "1"))
        self.assertEqual(resposta.url_danfe, "https://homologacao.focusnfe.com.br/arquivos/danfe.html")
        self.assertEqual(resposta.url_qrcode, "https://sefaz.exemplo/qr")

    def test_producao_usa_a_url_de_producao(self):
        api, sessao = cliente(RespostaFalsa(201, {"status": "autorizado"}), modo="producao")
        api.emitir_nfce("ref-1", {})
        self.assertTrue(sessao.chamadas[0]["url"].startswith("https://api.focusnfe.com.br/v2/"))

    def test_rejeicao_da_sefaz(self):
        api, _ = cliente(RespostaFalsa(201, {"status": "erro_autorizacao", "mensagem_sefaz": "Rejeição: NCM inexistente"}))
        resposta = api.emitir_nfce("ref-1", {})
        self.assertEqual(resposta.status, "erro_autorizacao")
        self.assertIn("NCM inexistente", resposta.mensagem)

    def test_erro_de_validacao_422_vira_rejeicao_com_mensagem(self):
        api, _ = cliente(RespostaFalsa(422, {"codigo": "erro_validacao", "mensagem": "Código CSC não configurado"}))
        resposta = api.emitir_nfce("ref-1", {})
        self.assertEqual(resposta.status, "erro_autorizacao")
        self.assertEqual(resposta.mensagem, "Código CSC não configurado")

    def test_consulta_de_referencia_desconhecida(self):
        api, sessao = cliente(RespostaFalsa(404, {"codigo": "nao_encontrado", "mensagem": "Nota fiscal não encontrada"}))
        resposta = api.consultar_nfce("ref/estranha")
        self.assertEqual(resposta.status, "nao_encontrado")
        self.assertEqual(sessao.chamadas[0]["metodo"], "GET")
        self.assertTrue(sessao.chamadas[0]["url"].endswith("/v2/nfce/ref%2Festranha"))  # referência escapada

    def test_cancelamento_envia_justificativa(self):
        api, sessao = cliente(RespostaFalsa(200, {"status": "cancelado", "mensagem_sefaz": "Cancelamento homologado"}))
        resposta = api.cancelar_nfce("ref-1", "Cancelamento da venda #1: cliente desistiu")
        self.assertEqual(resposta.status, "cancelado")
        self.assertEqual(sessao.chamadas[0]["metodo"], "DELETE")
        self.assertEqual(sessao.chamadas[0]["json"], {"justificativa": "Cancelamento da venda #1: cliente desistiu"})

    def test_cancelamento_recusado(self):
        api, _ = cliente(RespostaFalsa(422, {"mensagem": "Prazo de cancelamento superior ao previsto"}))
        resposta = api.cancelar_nfce("ref-1", "Justificativa longa o bastante")
        self.assertEqual(resposta.status, "erro_cancelamento")
        self.assertIn("Prazo", resposta.mensagem)

    def test_falhas_de_comunicacao_viram_erro_seguro_sem_token(self):
        casos = [
            requests.Timeout("lento"),
            requests.ConnectionError("sem rede"),
            RespostaFalsa(401),
            RespostaFalsa(429),
            RespostaFalsa(503),
            RespostaFalsa(200, json_invalido=True),
        ]
        for caso in casos:
            with self.subTest(caso=caso):
                api, _ = cliente(caso)
                with self.assertRaises(FocusIndisponivelError) as contexto:
                    api.emitir_nfce("ref-1", {})
                self.assertNotIn(TOKEN, str(contexto.exception))

    def test_logs_nao_registram_o_token(self):
        api, _ = cliente(RespostaFalsa(201, {"status": "autorizado"}))
        with self.assertLogs("apps.integracoes.focus_nfe", level="INFO") as logs:
            api.emitir_nfce("ref-1", {"cnpj_emitente": "123"})
        self.assertTrue(any("HTTP 201" in linha for linha in logs.output))
        self.assertFalse(any(TOKEN in linha for linha in logs.output))


class ObterProvedorTests(SimpleTestCase):
    @override_settings(FOCUS_NFE_MODO="simulado")
    def test_modo_simulado(self):
        self.assertIsInstance(focus_nfe.obter_provedor(), ProvedorSimulado)

    @override_settings(FOCUS_NFE_MODO="homologacao", FOCUS_NFE_TOKEN="", FOCUS_NFE_CNPJ_EMITENTE="12345678000195")
    def test_modo_real_sem_token_nao_chama_a_rede(self):
        with self.assertRaisesMessage(FocusIndisponivelError, "FOCUS_NFE_TOKEN"):
            focus_nfe.obter_provedor()

    @override_settings(FOCUS_NFE_MODO="homologacao", FOCUS_NFE_TOKEN=TOKEN, FOCUS_NFE_CNPJ_EMITENTE="123")
    def test_modo_real_com_cnpj_invalido(self):
        with self.assertRaisesMessage(FocusIndisponivelError, "14 dígitos"):
            focus_nfe.obter_provedor()

    @override_settings(FOCUS_NFE_MODO="homologacao", FOCUS_NFE_TOKEN=TOKEN, FOCUS_NFE_CNPJ_EMITENTE="12345678000195")
    def test_modo_real_configurado(self):
        provedor = focus_nfe.obter_provedor()
        self.assertIsInstance(provedor, ClienteFocusNfe)
        self.assertEqual(provedor.base_url, "https://homologacao.focusnfe.com.br")


class UtilitariosTests(SimpleTestCase):
    def test_valor_decimal_sem_float(self):
        self.assertEqual(focus_nfe.valor_decimal(4750), "47.50")
        self.assertEqual(focus_nfe.valor_decimal(5), "0.05")
        self.assertEqual(focus_nfe.valor_decimal(123456789), "1234567.89")

    def test_digito_verificador_modulo_11(self):
        # 43 dígitos "0" → soma 0 → resto 0 → dígito 0; "1" × 43 → soma 2..9 repetidos.
        self.assertEqual(focus_nfe._digito_verificador("0" * 43), "0")
        soma = sum(2 + i % 8 for i in range(43))
        esperado = "0" if soma % 11 < 2 else str(11 - soma % 11)
        self.assertEqual(focus_nfe._digito_verificador("1" * 43), esperado)


class MontarNfceTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = Usuario.objects.create_user("admin", "Ana", "Senha-Forte-123", perfil=Usuario.Perfil.ADMINISTRADOR)
        categoria = Categoria.objects.create(nome="Cervejas")
        cls.lata = Produto.objects.create(
            categoria=categoria, codigo_interno="CERV-001", nome="Cerveja Lata", ncm="22030000",
            preco_unitario_centavos=450, unidades_por_caixa=12,
        )
        estoque_services.registrar_entrada(produto_id=cls.lata.id, usuario=cls.admin, quantidade=100)
        Caixa.objects.create(operador_abertura=cls.admin, valor_inicial_centavos=0)
        cls.venda, _ = vendas_services.finalizar_venda(
            usuario=cls.admin,
            operacao_uid="uid-1",
            itens=[{"produto_id": cls.lata.id, "modo_venda": "CAIXA", "quantidade": 1},
                   {"produto_id": cls.lata.id, "modo_venda": "UNIDADE", "quantidade": 3}],
            pagamentos=[{"forma": "PIX", "valor_aplicado_centavos": 5000},
                        {"forma": "DINHEIRO", "valor_aplicado_centavos": 1750, "valor_recebido_centavos": 2000}],
        )

    def test_itens_em_unidades_com_valores_exatos(self):
        dados = focus_nfe.montar_nfce(self.venda, cnpj_emitente="12345678000195", ambiente="producao")
        self.assertEqual(dados["cnpj_emitente"], "12345678000195")
        self.assertEqual(dados["natureza_operacao"], "VENDA AO CONSUMIDOR")
        caixa, avulso = dados["items"]
        # A caixa vira 12 unidades: a nota sai em UN, com o preço unitário do snapshot.
        self.assertEqual(caixa["quantidade_comercial"], 12)
        self.assertEqual(caixa["valor_unitario_comercial"], "4.50")
        self.assertEqual(caixa["valor_bruto"], "54.00")
        self.assertEqual(caixa["codigo_ncm"], "22030000")
        self.assertEqual(caixa["descricao"], "Cerveja Lata")
        self.assertEqual((caixa["cfop"], caixa["icms_situacao_tributaria"], caixa["icms_origem"]), ("5102", "102", "0"))
        self.assertEqual(avulso["numero_item"], 2)
        self.assertEqual(avulso["valor_bruto"], "13.50")

    def test_pagamentos_com_codigos_da_nfce_e_valor_aplicado(self):
        dados = focus_nfe.montar_nfce(self.venda, cnpj_emitente="12345678000195", ambiente="producao")
        self.assertEqual(dados["formas_pagamento"], [
            {"forma_pagamento": "17", "valor_pagamento": "50.00"},
            {"forma_pagamento": "01", "valor_pagamento": "17.50"},
        ])

    def test_homologacao_exige_descricao_padrao_no_primeiro_item(self):
        dados = focus_nfe.montar_nfce(self.venda, cnpj_emitente="12345678000195", ambiente="homologacao")
        self.assertEqual(dados["items"][0]["descricao"], focus_nfe.DESCRICAO_HOMOLOGACAO)
        self.assertEqual(dados["items"][1]["descricao"], "Cerveja Lata")
