"""Fluxo da NFC-e pela API: preparo na venda, envio automático, reenvio, lote, consulta e cancelamento."""

from datetime import timedelta
from unittest import mock

from django.test import override_settings
from django.utils import timezone

from apps.integracoes.focus_nfe import FocusIndisponivelError, RespostaFocus
from apps.integracoes.models import NotaFiscal
from apps.vendas.models import Venda
from apps.vendas.tests.test_vendas import BaseVendaTest

URL = "/api/v1/notas-fiscais/"
AUTORIZADA = RespostaFocus(status="autorizado", chave="5" * 44, numero="10", serie="1", mensagem="Autorizado",
                           url_danfe="https://homologacao.focusnfe.com.br/arquivos/danfe.html")
FORA_DO_AR = FocusIndisponivelError("A Focus NFe está indisponível no momento.")
Status = NotaFiscal.Status


class ProvedorFalso:
    """Devolve as respostas configuradas por operação e registra as chamadas."""

    def __init__(self, emitir=(), consultar=(), cancelar=()):
        self.filas = {"emitir": list(emitir), "consultar": list(consultar), "cancelar": list(cancelar)}
        self.chamadas = []

    def _proxima(self, operacao, *args):
        self.chamadas.append((operacao, *args))
        resposta = self.filas[operacao].pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta

    def emitir_nfce(self, referencia, dados):
        return self._proxima("emitir", referencia, dados)

    def consultar_nfce(self, referencia):
        return self._proxima("consultar", referencia)

    def cancelar_nfce(self, referencia, justificativa):
        return self._proxima("cancelar", referencia, justificativa)

    def operacoes(self):
        return [c[0] for c in self.chamadas]


def usar(provedor):
    return mock.patch("apps.integracoes.focus_nfe.obter_provedor", return_value=provedor)


REAL = override_settings(FOCUS_NFE_MODO="homologacao", FOCUS_NFE_TOKEN="t", FOCUS_NFE_CNPJ_EMITENTE="12345678000195")


class BaseNotaTest(BaseVendaTest):
    def setUp(self):
        super().setUp()
        for produto in (self.lata, self.long_neck):
            produto.ncm = "22030000"
            produto.save(update_fields=["ncm"])

    def nota_da(self, venda_id):
        return NotaFiscal.objects.get(venda_id=venda_id)

    def transmitir(self, nota_id):
        return self.client.post(f"{URL}{nota_id}/transmitir/")


class EnvioAutomaticoTests(BaseNotaTest):
    """Modo padrão (simulado): a nota sai autorizada junto com a venda."""

    def test_finalizar_venda_ja_devolve_a_nfce_autorizada(self):
        resposta = self.venda_simples()
        self.assertEqual(resposta.status_code, 201, resposta.data)
        nota = resposta.data["nota_fiscal"]
        self.assertEqual(nota["status"], "AUTORIZADA")
        self.assertEqual(nota["ambiente"], "SIMULADO")
        self.assertEqual(len(nota["chave"]), 44)
        self.assertTrue(nota["cancelavel"])
        self.assertIsNotNone(nota["cancelavel_ate"])
        self.assertEqual(nota["tentativas"], 1)
        self.assertNotIn("referencia", nota)
        self.assertEqual(resposta.data["nota_fiscal_status"], "AUTORIZADA")

    def test_reenvio_da_mesma_venda_nao_emite_outra_nota(self):
        itens = [{"produto_id": self.lata.id, "quantidade": 1}]
        pagamentos = [{"forma": "PIX", "valor_aplicado_centavos": 450}]
        primeira = self.vender(itens, pagamentos, "mesma-operacao")
        segunda = self.vender(itens, pagamentos, "mesma-operacao")
        self.assertEqual(segunda.status_code, 200)
        self.assertEqual(primeira.data["nota_fiscal"]["chave"], segunda.data["nota_fiscal"]["chave"])
        self.assertEqual(NotaFiscal.objects.count(), 1)
        self.assertEqual(segunda.data["nota_fiscal"]["tentativas"], 1)

    def test_venda_recusada_nao_deixa_nota(self):
        resposta = self.venda_simples(quantidade=999)  # estoque insuficiente: nada é gravado
        self.assertEqual(resposta.status_code, 400)
        self.assertFalse(NotaFiscal.objects.exists())

    def test_produto_sem_ncm_vende_e_deixa_a_nota_pendente_com_o_motivo(self):
        self.lata.ncm = ""
        self.lata.save(update_fields=["ncm"])
        resposta = self.venda_simples()
        self.assertEqual(resposta.status_code, 201)
        nota = resposta.data["nota_fiscal"]
        self.assertEqual(nota["status"], "PENDENTE")
        self.assertIn("Cerveja Lata", nota["mensagem"])
        self.assertEqual(nota["tentativas"], 0)
        # Corrigido o cadastro, o reenvio autoriza.
        self.lata.ncm = "22030000"
        self.lata.save(update_fields=["ncm"])
        reenvio = self.transmitir(nota["id"])
        self.assertEqual(reenvio.status_code, 200)
        self.assertEqual(reenvio.data["status"], "AUTORIZADA")

    def test_reenvio_sem_ncm_responde_400_com_a_lista(self):
        self.lata.ncm = ""
        self.lata.save(update_fields=["ncm"])
        nota_id = self.venda_simples().data["nota_fiscal"]["id"]
        resposta = self.transmitir(nota_id)
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "dados_fiscais_incompletos")
        self.assertEqual(resposta.data["erros"]["produtos_sem_ncm"], ["Cerveja Lata"])
        self.assertIn("NCM", NotaFiscal.objects.get(pk=nota_id).mensagem)

    @REAL
    def test_focus_fora_do_ar_nao_impede_a_venda(self):
        with usar(ProvedorFalso(emitir=[FORA_DO_AR])):
            resposta = self.venda_simples()
        self.assertEqual(resposta.status_code, 201)
        self.assertEqual(resposta.data["status"], "FINALIZADA")
        self.assertEqual(resposta.data["nota_fiscal"]["status"], "ERRO_COMUNICACAO")
        self.assertIn("indisponível", resposta.data["nota_fiscal"]["mensagem"])

    @override_settings(FOCUS_NFE_MODO="homologacao", FOCUS_NFE_TOKEN="", FOCUS_NFE_CNPJ_EMITENTE="")
    def test_modo_real_sem_configuracao_vende_e_deixa_pendente(self):
        resposta = self.venda_simples()
        self.assertEqual(resposta.status_code, 201)
        nota = resposta.data["nota_fiscal"]
        self.assertEqual(nota["status"], "PENDENTE")
        self.assertIn("FOCUS_NFE_TOKEN", nota["mensagem"])
        reenvio = self.transmitir(nota["id"])
        self.assertEqual(reenvio.status_code, 502)
        self.assertEqual(reenvio.data["codigo"], "focus_nfe_nao_configurada")


@REAL
class ReenvioTests(BaseNotaTest):
    """Fluxos de erro e reenvio com o provedor real substituído por um falso."""

    def vender_com(self, provedor):
        with usar(provedor):
            return self.venda_simples().data["nota_fiscal"]

    def test_envia_a_nfce_montada_com_a_referencia_preparada(self):
        provedor = ProvedorFalso(emitir=[AUTORIZADA])
        nota = self.vender_com(provedor)
        self.assertEqual(nota["status"], "AUTORIZADA")
        self.assertEqual(nota["ambiente"], "HOMOLOGACAO")
        self.assertEqual(nota["url_danfe"], AUTORIZADA.url_danfe)
        _, referencia, dados = provedor.chamadas[0]
        self.assertEqual(referencia, NotaFiscal.objects.get(pk=nota["id"]).referencia)
        self.assertTrue(referencia.startswith(f"centralbeer-v{nota['venda']}-t0-"))
        self.assertEqual(dados["cnpj_emitente"], "12345678000195")

    def test_rejeicao_fica_registrada_e_reenvio_usa_nova_referencia(self):
        nota = self.vender_com(ProvedorFalso(emitir=[RespostaFocus(status="erro_autorizacao",
                                                                     mensagem="Rejeição: CFOP inválido")]))
        self.assertEqual(nota["status"], "REJEITADA")
        self.assertIn("CFOP inválido", nota["mensagem"])
        antiga = NotaFiscal.objects.get(pk=nota["id"]).referencia
        provedor = ProvedorFalso(emitir=[AUTORIZADA])
        with usar(provedor):
            resposta = self.transmitir(nota["id"])
        self.assertEqual(resposta.data["status"], "AUTORIZADA")
        self.assertEqual(resposta.data["tentativas"], 2)
        self.assertNotEqual(provedor.chamadas[0][1], antiga)
        self.assertEqual(provedor.operacoes(), ["emitir"])

    def test_reenvio_apos_timeout_consulta_antes_e_nao_emite_em_dobro(self):
        nota = self.vender_com(ProvedorFalso(emitir=[FORA_DO_AR]))
        referencia = NotaFiscal.objects.get(pk=nota["id"]).referencia
        provedor = ProvedorFalso(consultar=[AUTORIZADA])  # a nota tinha sido autorizada lá
        with usar(provedor):
            resposta = self.transmitir(nota["id"])
        self.assertEqual(resposta.data["status"], "AUTORIZADA")
        self.assertEqual(provedor.chamadas, [("consultar", referencia)])

    def test_reenvio_apos_timeout_emite_se_a_focus_nao_conhece_a_referencia(self):
        nota = self.vender_com(ProvedorFalso(emitir=[FORA_DO_AR]))
        antiga = NotaFiscal.objects.get(pk=nota["id"]).referencia
        provedor = ProvedorFalso(consultar=[RespostaFocus(status="nao_encontrado")], emitir=[AUTORIZADA])
        with usar(provedor):
            self.assertEqual(self.transmitir(nota["id"]).data["status"], "AUTORIZADA")
        self.assertEqual(provedor.operacoes(), ["consultar", "emitir"])
        self.assertNotEqual(provedor.chamadas[1][1], antiga)

    def test_reenvio_falhando_de_novo_responde_502_e_segue_pendente(self):
        nota = self.vender_com(ProvedorFalso(emitir=[FORA_DO_AR]))
        with usar(ProvedorFalso(consultar=[FORA_DO_AR])):
            resposta = self.transmitir(nota["id"])
        self.assertEqual(resposta.status_code, 502)
        self.assertEqual(resposta.data["codigo"], "focus_nfe_indisponivel")
        self.assertEqual(NotaFiscal.objects.get(pk=nota["id"]).status, Status.ERRO_COMUNICACAO)

    def test_envio_em_andamento_bloqueia_clique_duplo(self):
        nota = self.vender_com(ProvedorFalso(emitir=[RespostaFocus(status="processando_autorizacao")]))
        self.assertEqual(nota["status"], "PROCESSANDO")
        resposta = self.transmitir(nota["id"])
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "emissao_em_andamento")

    def test_processamento_antigo_e_consultado_no_reenvio(self):
        nota = self.vender_com(ProvedorFalso(emitir=[RespostaFocus(status="processando_autorizacao")]))
        NotaFiscal.objects.filter(pk=nota["id"]).update(solicitada_em=timezone.now() - timedelta(minutes=2))
        provedor = ProvedorFalso(consultar=[AUTORIZADA])
        with usar(provedor):
            self.assertEqual(self.transmitir(nota["id"]).data["status"], "AUTORIZADA")
        self.assertEqual(provedor.operacoes(), ["consultar"])

    def test_nota_autorizada_nao_e_reenviada(self):
        nota = self.vender_com(ProvedorFalso(emitir=[AUTORIZADA]))
        provedor = ProvedorFalso()
        with usar(provedor):
            self.assertEqual(self.transmitir(nota["id"]).data["status"], "AUTORIZADA")
        self.assertEqual(provedor.chamadas, [])

    def test_lote_envia_pendentes_e_ignora_rejeitadas(self):
        pendentes = [self.vender_com(ProvedorFalso(emitir=[FORA_DO_AR]))["id"] for _ in range(2)]
        rejeitada = self.vender_com(ProvedorFalso(emitir=[RespostaFocus(status="erro_autorizacao")]))["id"]
        provedor = ProvedorFalso(consultar=[RespostaFocus(status="nao_encontrado")] * 2, emitir=[AUTORIZADA] * 2)
        with usar(provedor):
            resposta = self.client.post(f"{URL}transmitir-pendentes/")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data, {"processadas": 2, "autorizadas": 2, "rejeitadas": 0, "pendentes": 0,
                                         "restantes": 1})
        self.assertTrue(all(NotaFiscal.objects.get(pk=i).status == Status.AUTORIZADA for i in pendentes))
        self.assertEqual(NotaFiscal.objects.get(pk=rejeitada).status, Status.REJEITADA)

    def test_lote_para_na_primeira_falha_de_comunicacao(self):
        for _ in range(3):
            self.vender_com(ProvedorFalso(emitir=[FORA_DO_AR]))
        provedor = ProvedorFalso(consultar=[FORA_DO_AR])
        with usar(provedor):
            resposta = self.client.post(f"{URL}transmitir-pendentes/")
        self.assertEqual(resposta.data["processadas"], 1)
        self.assertEqual(resposta.data["pendentes"], 1)
        self.assertEqual(resposta.data["restantes"], 3)
        self.assertEqual(len(provedor.chamadas), 1)


class ConsultaTests(BaseNotaTest):
    def setUp(self):
        super().setUp()
        self.autorizada = self.venda_simples().data["nota_fiscal"]
        self.lata.ncm = ""
        self.lata.save(update_fields=["ncm"])
        self.pendente = self.venda_simples().data["nota_fiscal"]
        self.lata.ncm = "22030000"
        self.lata.save(update_fields=["ncm"])
        self.autenticar(self.admin)
        cancelada = self.venda_simples().data
        self.cancelar(cancelada["id"])
        self.descartada_venda = self.vender([{"produto_id": self.long_neck.id, "quantidade": 1}],
                                            [{"forma": "PIX", "valor_aplicado_centavos": 700}]).data
        NotaFiscal.objects.filter(venda_id=self.descartada_venda["id"]).update(status=Status.PENDENTE, chave=None,
                                                                               autorizada_em=None)
        self.cancelar(self.descartada_venda["id"])

    def ids(self, **params):
        return {n["id"] for n in self.client.get(URL, params).data["results"]}

    def test_filtra_por_situacao(self):
        self.assertEqual(self.ids(situacao="autorizadas"), {self.autorizada["id"]})
        self.assertEqual(self.ids(situacao="pendentes"), {self.pendente["id"]})
        self.assertEqual(len(self.ids(situacao="canceladas")), 1)
        self.assertEqual(len(self.ids(situacao="descartadas")), 1)
        self.assertEqual(self.ids(situacao="rejeitadas"), set())

    def test_contagem_por_situacao(self):
        dados = self.client.get(f"{URL}contagem/").data
        self.assertEqual(dados, {"total": 4, "pendentes": 1, "autorizadas": 1, "canceladas": 1, "rejeitadas": 0,
                                 "descartadas": 1})

    def test_filtra_por_periodo(self):
        hoje = timezone.localdate()
        self.assertEqual(len(self.ids(data_inicio=hoje, data_fim=hoje)), 4)
        ontem = hoje - timedelta(days=1)
        self.assertEqual(self.ids(data_fim=ontem), set())
        self.assertEqual(self.client.get(f"{URL}contagem/", {"data_fim": ontem}).data["total"], 0)

    def test_busca_por_venda_e_numero(self):
        self.assertEqual(self.ids(busca=f"#{self.autorizada['venda']}"), {self.autorizada["id"]})
        self.assertEqual(self.ids(busca=self.autorizada["numero"]) & {self.autorizada["id"]}, {self.autorizada["id"]})

    def test_data_invalida_na_contagem(self):
        self.assertEqual(self.client.get(f"{URL}contagem/", {"data_inicio": "2026-13-45"}).status_code, 400)

    def test_atendente_consulta_e_reenvia(self):
        self.autenticar(self.atendente)
        self.assertEqual(self.client.get(URL).status_code, 200)
        self.assertEqual(self.transmitir(self.autorizada["id"]).status_code, 200)

    def test_exige_autenticacao(self):
        self.client.credentials()
        self.assertEqual(self.client.get(URL).status_code, 401)
        self.assertEqual(self.transmitir(self.autorizada["id"]).status_code, 401)

    def test_configuracao_informa_o_modo_sem_expor_token(self):
        dados = self.client.get(f"{URL}configuracao/").data
        self.assertEqual(dados["modo"], "simulado")
        self.assertFalse(dados["com_valor_fiscal"])
        self.assertTrue(dados["configurada"])
        self.assertNotIn("token", str(dados).lower())

    def test_nota_de_venda_cancelada_nao_e_enviada(self):
        descartada = self.nota_da(self.descartada_venda["id"])
        resposta = self.transmitir(descartada.pk)
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "venda_cancelada")


class CancelamentoTests(BaseNotaTest):
    """Decisão do usuário: nota autorizada só se cancela até 30 min após a autorização;
    depois disso nem a nota nem a venda podem ser canceladas."""

    def setUp(self):
        super().setUp()
        self.venda_id = self.venda_simples().data["id"]  # simulado: já autorizada
        self.saldo_antes = self.saldo(self.lata)
        self.autenticar(self.admin)

    def assert_venda_intacta(self):
        self.assertEqual(Venda.objects.get(pk=self.venda_id).status, Venda.Status.FINALIZADA)
        self.assertEqual(self.saldo(self.lata), self.saldo_antes)

    def test_dentro_do_prazo_cancela_a_nota_e_a_venda(self):
        resposta = self.cancelar(self.venda_id, motivo="Cliente desistiu")
        self.assertEqual(resposta.status_code, 200, resposta.data)
        self.assertEqual(resposta.data["nota_fiscal"]["status"], "CANCELADA")
        self.assertFalse(resposta.data["nota_fiscal"]["cancelavel"])
        nota = self.nota_da(self.venda_id)
        self.assertEqual(nota.justificativa_cancelamento, f"Cancelamento da venda #{self.venda_id}: Cliente desistiu")
        self.assertEqual(self.saldo(self.lata), self.saldo_antes + 2)

    def test_depois_de_30_minutos_bloqueia_sem_chamar_a_focus(self):
        NotaFiscal.objects.filter(venda_id=self.venda_id).update(autorizada_em=timezone.now() - timedelta(minutes=31))
        provedor = ProvedorFalso()
        with usar(provedor):
            resposta = self.cancelar(self.venda_id)
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "nota_fiscal_nao_cancelada")
        self.assertIn("prazo de cancelamento", resposta.data["detail"])
        self.assertEqual(provedor.chamadas, [])
        self.assert_venda_intacta()
        nota = self.client.get(f"/api/v1/vendas/{self.venda_id}/").data["nota_fiscal"]
        self.assertFalse(nota["cancelavel"])

    def test_focus_recusando_bloqueia(self):
        provedor = ProvedorFalso(cancelar=[RespostaFocus(status="erro_cancelamento", mensagem="Rejeição 501")],
                                 consultar=[AUTORIZADA])
        with usar(provedor):
            resposta = self.cancelar(self.venda_id)
        self.assertEqual(resposta.status_code, 409)
        self.assertIn("Rejeição 501", resposta.data["detail"])
        self.assert_venda_intacta()

    def test_focus_indisponivel_bloqueia_com_502(self):
        with usar(ProvedorFalso(cancelar=[FORA_DO_AR])):
            resposta = self.cancelar(self.venda_id)
        self.assertEqual(resposta.status_code, 502)
        self.assertIn("A venda não foi cancelada", resposta.data["detail"])
        self.assert_venda_intacta()

    def test_cancelamento_ja_feito_na_focus_e_reconhecido(self):
        provedor = ProvedorFalso(cancelar=[RespostaFocus(status="erro_cancelamento", mensagem="Já cancelada")],
                                 consultar=[RespostaFocus(status="cancelado")])
        with usar(provedor):
            self.assertEqual(self.cancelar(self.venda_id).status_code, 200)
        self.assertEqual(self.nota_da(self.venda_id).status, Status.CANCELADA)

    def test_nota_pendente_e_descartada_sem_chamar_a_focus(self):
        NotaFiscal.objects.filter(venda_id=self.venda_id).update(status=Status.PENDENTE, chave=None, autorizada_em=None)
        provedor = ProvedorFalso()
        with usar(provedor):
            self.assertEqual(self.cancelar(self.venda_id).status_code, 200)
        self.assertEqual(self.nota_da(self.venda_id).status, Status.DESCARTADA)
        self.assertEqual(provedor.chamadas, [])

    def test_nota_incerta_inexistente_na_focus_e_descartada(self):
        NotaFiscal.objects.filter(venda_id=self.venda_id).update(
            status=Status.ERRO_COMUNICACAO, chave=None, autorizada_em=None)
        provedor = ProvedorFalso(consultar=[RespostaFocus(status="nao_encontrado")])
        with usar(provedor):
            resposta = self.cancelar(self.venda_id)
        self.assertEqual(resposta.status_code, 200, resposta.data)
        self.assertEqual(self.nota_da(self.venda_id).status, Status.DESCARTADA)

    def test_nota_ainda_processando_bloqueia(self):
        NotaFiscal.objects.filter(venda_id=self.venda_id).update(
            status=Status.PROCESSANDO, chave=None, autorizada_em=None)
        with usar(ProvedorFalso(consultar=[RespostaFocus(status="processando_autorizacao")])):
            resposta = self.cancelar(self.venda_id)
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "nota_em_processamento")
        self.assert_venda_intacta()
