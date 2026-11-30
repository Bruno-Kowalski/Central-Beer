"""Cliente da Focus NFe (API v2, NFC-e) e provedor simulado com a mesma interface.

Isolado das regras de venda: os services chamam `obter_provedor()` e recebem uma
`RespostaFocus` normalizada, sem saber se a resposta veio da API real ou da simulação.

Documentação: https://doc.focusnfe.com.br/ (autenticação HTTP Basic com o token como
usuário e senha vazia; NFC-e síncrona em POST /v2/nfce?ref=; cancelamento em até
30 minutos com DELETE /v2/nfce/{ref} e justificativa de 15 a 255 caracteres).
"""

import logging
import time
from dataclasses import dataclass
from urllib.parse import quote

import requests
from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

URLS = {
    "homologacao": "https://homologacao.focusnfe.com.br",
    "producao": "https://api.focusnfe.com.br",
}

# Formas de pagamento da NFC-e (tPag): 01 dinheiro, 03 crédito, 04 débito, 17 PIX.
CODIGO_FORMA_PAGAMENTO = {"DINHEIRO": "01", "CREDITO": "03", "DEBITO": "04", "PIX": "17"}

# Na homologação, a SEFAZ exige esta descrição no primeiro item da NFC-e.
DESCRICAO_HOMOLOGACAO = "NOTA FISCAL EMITIDA EM AMBIENTE DE HOMOLOGACAO - SEM VALOR FISCAL"


class FocusIndisponivelError(Exception):
    """Falha de comunicação ou de configuração: o resultado na Focus é desconhecido.
    A mensagem é segura para o usuário (sem token nem corpo bruto da resposta)."""


@dataclass(frozen=True)
class RespostaFocus:
    """Resultado normalizado. `status` segue os valores da Focus: autorizado,
    erro_autorizacao, processando_autorizacao, cancelado, erro_cancelamento ou
    nao_encontrado (consulta de uma referência que a Focus não conhece)."""

    status: str
    chave: str | None = None
    numero: str = ""
    serie: str = ""
    mensagem: str = ""
    url_danfe: str = ""
    url_qrcode: str = ""


def valor_decimal(centavos):
    """4750 → "47.50" (formato decimal da API, sem passar por float)."""
    return f"{centavos // 100}.{centavos % 100:02d}"


def ratear_desconto(desconto, valores):
    """Divide o desconto (centavos) entre os itens, proporcional ao valor de cada um
    (método dos maiores restos): cada item recebe a parte inteira, e os centavos que
    sobram vão para os itens com a maior fração descartada. Nenhum item recebe
    desconto maior que o próprio valor."""
    total = sum(valores)
    if desconto <= 0 or total <= 0:
        return [0] * len(valores)
    desconto = min(desconto, total)  # garante que o laço abaixo termina
    partes = [desconto * v // total for v in valores]
    sobra = desconto - sum(partes)
    ordem = sorted(range(len(valores)), key=lambda i: (desconto * valores[i] % total, valores[i]), reverse=True)
    while sobra > 0:
        for indice in ordem:
            if sobra == 0:
                break
            if partes[indice] < valores[indice]:
                partes[indice] += 1
                sobra -= 1
    return partes


def montar_nfce(venda, *, cnpj_emitente, ambiente, agora=None):
    """Corpo da NFC-e a partir da venda (itens e pagamentos já gravados). Os valores
    saem do snapshot da venda; só o NCM vem do cadastro atual do produto."""
    agora = timezone.localtime(agora or timezone.now())
    itens = []
    itens_venda = list(venda.itens.select_related("produto").order_by("id"))
    descontos = ratear_desconto(venda.desconto_centavos, [i.subtotal_centavos for i in itens_venda])
    for numero, item in enumerate(itens_venda, start=1):
        descricao = item.produto.nome[:120]
        if numero == 1 and ambiente == "homologacao":
            descricao = DESCRICAO_HOMOLOGACAO
        preco = valor_decimal(item.preco_unitario_centavos_snapshot)
        dados_item = {
            "numero_item": numero,
            "codigo_produto": item.produto.codigo_interno,
            "descricao": descricao,
            "codigo_ncm": item.produto.ncm,
            "cfop": settings.FOCUS_NFE_CFOP,
            "unidade_comercial": "UN",
            "quantidade_comercial": item.quantidade_unidades_baixadas,
            "valor_unitario_comercial": preco,
            "unidade_tributavel": "UN",
            "quantidade_tributavel": item.quantidade_unidades_baixadas,
            "valor_unitario_tributavel": preco,
            "valor_bruto": valor_decimal(item.subtotal_centavos),
            "icms_origem": settings.FOCUS_NFE_ICMS_ORIGEM,
            "icms_situacao_tributaria": settings.FOCUS_NFE_ICMS_SITUACAO_TRIBUTARIA,
        }
        if descontos[numero - 1]:
            dados_item["valor_desconto"] = valor_decimal(descontos[numero - 1])
        itens.append(dados_item)
    pagamentos = [
        {"forma_pagamento": CODIGO_FORMA_PAGAMENTO[p.forma], "valor_pagamento": valor_decimal(p.valor_aplicado_centavos)}
        for p in venda.pagamentos.order_by("id")
    ]
    return {
        "cnpj_emitente": cnpj_emitente,
        "data_emissao": agora.isoformat(timespec="seconds"),
        "natureza_operacao": "VENDA AO CONSUMIDOR",
        "presenca_comprador": "1",  # operação presencial
        "modalidade_frete": "9",  # sem frete
        "local_destino": "1",  # operação interna
        "items": itens,
        "formas_pagamento": pagamentos,
    }


# --- API real -----------------------------------------------------------------


class ClienteFocusNfe:
    """Chamadas HTTP à Focus NFe com timeouts curtos. Nunca registra o token nem o corpo."""

    def __init__(self, *, modo, token, timeout_conexao, timeout_leitura, sessao=None):
        self.ambiente = modo
        self.base_url = URLS[modo]
        self._token = token
        self._timeout = (timeout_conexao, timeout_leitura)
        self._sessao = sessao or requests.Session()

    def emitir_nfce(self, referencia, dados):
        codigo, corpo = self._requisicao("POST", "/v2/nfce", params={"ref": referencia}, json=dados)
        if codigo in (400, 422):  # validação da Focus (dados, empresa ou CSC não configurados)
            return RespostaFocus(status="erro_autorizacao", mensagem=self._mensagem(corpo))
        return self._resposta(corpo)

    def consultar_nfce(self, referencia):
        codigo, corpo = self._requisicao("GET", f"/v2/nfce/{quote(referencia, safe='')}")
        if codigo == 404:
            return RespostaFocus(status="nao_encontrado", mensagem=self._mensagem(corpo))
        return self._resposta(corpo)

    def cancelar_nfce(self, referencia, justificativa):
        codigo, corpo = self._requisicao(
            "DELETE", f"/v2/nfce/{quote(referencia, safe='')}", json={"justificativa": justificativa}
        )
        if codigo in (400, 404, 422):
            return RespostaFocus(status="erro_cancelamento", mensagem=self._mensagem(corpo))
        return self._resposta(corpo)

    def _requisicao(self, metodo, caminho, *, params=None, json=None):
        inicio = time.monotonic()
        try:
            resposta = self._sessao.request(
                metodo,
                self.base_url + caminho,
                params=params,
                json=json,
                auth=(self._token, ""),
                timeout=self._timeout,
                headers={"Accept": "application/json"},
            )
        except requests.Timeout as erro:
            logger.warning("Focus NFe %s %s: tempo esgotado", metodo, caminho)
            raise FocusIndisponivelError("A Focus NFe demorou demais para responder.") from erro
        except requests.RequestException as erro:
            logger.warning("Focus NFe %s %s: falha de conexão (%s)", metodo, caminho, type(erro).__name__)
            raise FocusIndisponivelError("Não foi possível conectar à Focus NFe.") from erro

        duracao = int((time.monotonic() - inicio) * 1000)
        logger.info("Focus NFe %s %s -> HTTP %s em %s ms", metodo, caminho, resposta.status_code, duracao)
        if resposta.status_code in (401, 403):
            raise FocusIndisponivelError("A Focus NFe recusou as credenciais configuradas (token).")
        if resposta.status_code == 429:
            raise FocusIndisponivelError("Limite de requisições da Focus NFe atingido. Tente em instantes.")
        if resposta.status_code >= 500:
            raise FocusIndisponivelError("A Focus NFe está indisponível no momento.")
        try:
            corpo = resposta.json()
        except ValueError as erro:
            raise FocusIndisponivelError("A Focus NFe devolveu uma resposta inválida.") from erro
        return resposta.status_code, corpo if isinstance(corpo, dict) else {}

    @staticmethod
    def _mensagem(corpo):
        mensagem = corpo.get("mensagem_sefaz") or corpo.get("mensagem") or corpo.get("codigo") or ""
        erros = corpo.get("erros")
        if isinstance(erros, list) and erros:
            detalhes = "; ".join(str(e.get("mensagem", e)) if isinstance(e, dict) else str(e) for e in erros[:3])
            mensagem = f"{mensagem}: {detalhes}" if mensagem else detalhes
        return str(mensagem)[:500]

    def _resposta(self, corpo):
        chave = "".join(c for c in str(corpo.get("chave_nfe") or "") if c.isdigit()) or None
        return RespostaFocus(
            status=str(corpo.get("status") or "erro_autorizacao"),
            chave=chave,
            numero=str(corpo.get("numero") or ""),
            serie=str(corpo.get("serie") or ""),
            mensagem=self._mensagem(corpo),
            url_danfe=self._url(corpo.get("caminho_danfe")),
            url_qrcode=str(corpo.get("qrcode_url") or "")[:1000],
        )

    def _url(self, caminho):
        if not caminho:
            return ""
        caminho = str(caminho)
        return caminho if caminho.startswith(("https://", "http://")) else self.base_url + "/" + caminho.lstrip("/")


# --- Simulação ------------------------------------------------------------------


def _digito_verificador(chave43):
    """Dígito da chave de acesso (módulo 11, pesos 2 a 9 da direita para a esquerda)."""
    soma = sum(int(d) * (2 + i % 8) for i, d in enumerate(reversed(chave43)))
    resto = soma % 11
    return "0" if resto < 2 else str(11 - resto)


class ProvedorSimulado:
    """Imita a Focus sem rede e sem valor fiscal: sempre autoriza, e o cancelamento
    respeita o prazo de 30 minutos. O "estado remoto" é a própria tabela de notas."""

    ambiente = "simulado"
    CNPJ_FICTICIO = "00000000000000"

    def emitir_nfce(self, referencia, dados):
        from .models import NotaFiscal

        numero = NotaFiscal.objects.filter(ambiente=NotaFiscal.Ambiente.SIMULADO).exclude(numero="").count() + 1
        agora = timezone.localtime()
        cnpj = (dados.get("cnpj_emitente") or self.CNPJ_FICTICIO).zfill(14)[:14]
        # cUF 53 (DF) + AAMM + CNPJ + modelo 65 + série 001 + número + tpEmis 1 + código numérico
        base = f"53{agora:%y%m}{cnpj}65001{numero:09d}1{numero * 7919 % 10**8:08d}"
        return RespostaFocus(
            status="autorizado",
            chave=base + _digito_verificador(base),
            numero=str(numero),
            serie="1",
            mensagem="Autorizado o uso da NFC-e (simulação, sem valor fiscal).",
        )

    def consultar_nfce(self, referencia):
        from .models import NotaFiscal

        nota = NotaFiscal.objects.filter(referencia=referencia, chave__isnull=False).first()
        if nota is None:
            return RespostaFocus(status="nao_encontrado", mensagem="Referência não encontrada (simulação).")
        status = "cancelado" if nota.status == NotaFiscal.Status.CANCELADA else "autorizado"
        return RespostaFocus(status=status, chave=nota.chave, numero=nota.numero, serie=nota.serie)

    def cancelar_nfce(self, referencia, justificativa):
        from .models import PRAZO_CANCELAMENTO, NotaFiscal

        nota = NotaFiscal.objects.filter(referencia=referencia).first()
        if nota is None or nota.status not in (NotaFiscal.Status.AUTORIZADA, NotaFiscal.Status.CANCELADA):
            return RespostaFocus(status="erro_cancelamento", mensagem="NFC-e não autorizada (simulação).")
        if nota.status == NotaFiscal.Status.CANCELADA:
            return RespostaFocus(status="cancelado", mensagem="NFC-e já cancelada (simulação).")
        if timezone.now() - nota.autorizada_em > PRAZO_CANCELAMENTO:
            return RespostaFocus(
                status="erro_cancelamento",
                mensagem="Prazo de cancelamento da NFC-e (30 minutos após a emissão) encerrado (simulação).",
            )
        return RespostaFocus(status="cancelado", mensagem="Cancelamento homologado (simulação).")


def obter_provedor():
    """Provedor do modo configurado. Modo real sem token ou CNPJ → erro claro, sem chamar a rede."""
    modo = settings.FOCUS_NFE_MODO
    if modo == "simulado":
        return ProvedorSimulado()
    if not settings.FOCUS_NFE_TOKEN or len(settings.FOCUS_NFE_CNPJ_EMITENTE) != 14:
        raise FocusIndisponivelError(
            "Integração fiscal não configurada: informe FOCUS_NFE_TOKEN e FOCUS_NFE_CNPJ_EMITENTE (14 dígitos)."
        )
    return ClienteFocusNfe(
        modo=modo,
        token=settings.FOCUS_NFE_TOKEN,
        timeout_conexao=settings.FOCUS_NFE_TIMEOUT_CONEXAO,
        timeout_leitura=settings.FOCUS_NFE_TIMEOUT_LEITURA,
    )


def cnpj_emitente():
    return settings.FOCUS_NFE_CNPJ_EMITENTE or ProvedorSimulado.CNPJ_FICTICIO
