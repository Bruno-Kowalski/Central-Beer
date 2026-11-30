"""Regras da nota fiscal (NFC-e) de uma venda.

Fluxo (decisão do usuário, como nos PDVs de mercado):
1. `preparar_nfce` cria a nota PENDENTE dentro da transação da venda;
2. logo após o commit, `transmitir_automaticamente` envia à SEFAZ (via Focus);
3. se falhar, a nota fica pendente e pode ser reenviada (uma a uma ou em lote);
4. nota autorizada só pode ser cancelada até 30 minutos após a autorização.

A chamada à Focus nunca acontece com transação aberta na transmissão: a fase 1
reserva a tentativa (bloqueio curto), a fase 2 fala com a Focus e a fase 3 grava o
resultado. Assim uma Focus lenta não segura bloqueios de venda nem de caixa.
"""

import logging
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.core.exceptions import ConflitoError, RegraNegocioError, ServicoExternoError
from apps.vendas.models import Venda

from . import focus_nfe
from .focus_nfe import FocusIndisponivelError
from .models import NotaFiscal

logger = logging.getLogger(__name__)
Status = NotaFiscal.Status

# Uma tentativa "PROCESSANDO" mais antiga que isso é tratada como interrompida.
TEMPO_MAXIMO_PROCESSANDO = timedelta(seconds=60)
# Limite por chamada de "enviar pendentes" (cada envio pode levar segundos).
LIMITE_LOTE = 20

AMBIENTE_POR_MODO = {
    "simulado": NotaFiscal.Ambiente.SIMULADO,
    "homologacao": NotaFiscal.Ambiente.HOMOLOGACAO,
    "producao": NotaFiscal.Ambiente.PRODUCAO,
}


def _nova_referencia(venda_id, tentativa):
    # O sufixo aleatório evita colisão quando vários bancos (dev, produção) usam a mesma conta Focus.
    return f"centralbeer-v{venda_id}-t{tentativa}-{secrets.token_hex(4)}"


def _produtos_sem_ncm(venda):
    return sorted({i.produto.nome for i in venda.itens.select_related("produto") if len(i.produto.ncm) != 8})


def _aplicar(nota, resposta, *, agora):
    """Copia o resultado da Focus para a nota (sem salvar)."""
    if resposta.status == "autorizado":
        nota.status = Status.AUTORIZADA
        nota.chave = resposta.chave or nota.chave
        nota.numero = resposta.numero or nota.numero
        nota.serie = resposta.serie or nota.serie
        nota.url_danfe = resposta.url_danfe or nota.url_danfe
        nota.url_qrcode = resposta.url_qrcode or nota.url_qrcode
        nota.autorizada_em = nota.autorizada_em or agora
    elif resposta.status == "cancelado":
        nota.status = Status.CANCELADA
        nota.chave = resposta.chave or nota.chave
        nota.autorizada_em = nota.autorizada_em or agora
        nota.cancelada_em = nota.cancelada_em or agora
    elif resposta.status == "processando_autorizacao":
        nota.status = Status.PROCESSANDO
    else:  # erro_autorizacao, nao_encontrado ou status desconhecido
        nota.status = Status.REJEITADA
    nota.mensagem = (resposta.mensagem or nota.get_status_display())[:500]


# --- Preparo -------------------------------------------------------------------------


def preparar_nfce(venda, *, usuario):
    """Cria a nota PENDENTE da venda. Chamado DENTRO da transação de finalização:
    a venda e a nota nascem juntas (ou nenhuma das duas)."""
    return NotaFiscal.objects.create(
        venda=venda,
        ambiente=AMBIENTE_POR_MODO[settings.FOCUS_NFE_MODO],
        status=Status.PENDENTE,
        referencia=_nova_referencia(venda.pk, 0),
        solicitada_por=usuario,
        criada_em=venda.realizada_em,
    )


# --- Transmissão ----------------------------------------------------------------------


def transmitir_nfce(*, nota_id, usuario):
    """Envia (ou reenvia) a NFC-e pendente à SEFAZ. Devolve a nota atualizada.

    Se a tentativa anterior ficou incerta (timeout ou processamento), consulta a
    mesma referência antes: uma nota autorizada lá não é emitida de novo."""
    modo = settings.FOCUS_NFE_MODO
    # --- Fase 1: valida e reserva a tentativa -------------------------------------
    with transaction.atomic():
        nota = NotaFiscal.objects.select_for_update().select_related("venda").filter(pk=nota_id).first()
        if nota is None:
            raise RegraNegocioError("Nota fiscal não encontrada.", codigo="nota_nao_encontrada")
        agora = timezone.now()
        if nota.status == Status.AUTORIZADA:
            return nota
        if nota.status in (Status.CANCELADA, Status.DESCARTADA) or nota.venda.status == Venda.Status.CANCELADA:
            raise ConflitoError("A venda desta nota foi cancelada: a NFC-e não pode ser enviada.",
                                codigo="venda_cancelada")
        if (nota.status == Status.PROCESSANDO and nota.solicitada_em
                and agora - nota.solicitada_em < TEMPO_MAXIMO_PROCESSANDO):
            raise ConflitoError(
                "O envio desta NFC-e já está em andamento. Aguarde alguns segundos.", codigo="emissao_em_andamento"
            )
        # Impedimentos deixam a nota pendente com o motivo gravado: o motivo é salvo
        # depois do bloco (levantar o erro dentro do atomic desfaria a gravação).
        impedimento = None
        sem_ncm = _produtos_sem_ncm(nota.venda)
        if sem_ncm:
            impedimento = RegraNegocioError(
                "Cadastre o NCM (8 dígitos) dos produtos antes de enviar a NFC-e: " + ", ".join(sem_ncm) + ".",
                codigo="dados_fiscais_incompletos",
                erros={"produtos_sem_ncm": sem_ncm},
            )
        else:
            try:
                provedor = focus_nfe.obter_provedor()
            except FocusIndisponivelError as erro:
                impedimento = ServicoExternoError(str(erro), codigo="focus_nfe_nao_configurada")
        if impedimento is None:  # reserva a tentativa ainda sob o mesmo bloqueio
            incerta = nota.status in (Status.PROCESSANDO, Status.ERRO_COMUNICACAO)
            nota.tentativas += 1
            if nota.status == Status.REJEITADA:  # a referência rejeitada não pode ser reaproveitada
                nota.referencia = _nova_referencia(nota.venda_id, nota.tentativas)
            nota.ambiente = AMBIENTE_POR_MODO[modo]
            nota.status = Status.PROCESSANDO
            nota.mensagem = ""
            nota.solicitada_por = usuario
            nota.solicitada_em = agora
            nota.save()
            dados = focus_nfe.montar_nfce(nota.venda, cnpj_emitente=focus_nfe.cnpj_emitente(), ambiente=modo)

    if impedimento is not None:
        NotaFiscal.objects.filter(pk=nota_id).update(mensagem=impedimento.mensagem[:500])
        raise impedimento

    # --- Fase 2: fala com a Focus, sem transação aberta ----------------------------
    try:
        resposta = None
        if incerta:
            consulta = provedor.consultar_nfce(nota.referencia)
            if consulta.status in ("autorizado", "cancelado", "processando_autorizacao"):
                resposta = consulta
            else:  # a tentativa anterior não chegou a gerar nota: emite com nova referência
                nota.referencia = _nova_referencia(nota.venda_id, nota.tentativas)
                NotaFiscal.objects.filter(pk=nota.pk).update(referencia=nota.referencia)
        if resposta is None:
            resposta = provedor.emitir_nfce(nota.referencia, dados)
    except FocusIndisponivelError as erro:
        NotaFiscal.objects.filter(pk=nota.pk).update(status=Status.ERRO_COMUNICACAO, mensagem=str(erro)[:500])
        raise ServicoExternoError(
            f"{erro} A venda continua registrada e a NFC-e ficou pendente para reenvio.",
            codigo="focus_nfe_indisponivel",
        ) from erro

    # --- Fase 3: grava o resultado ---------------------------------------------------
    with transaction.atomic():
        nota = NotaFiscal.objects.select_for_update().get(pk=nota.pk)
        _aplicar(nota, resposta, agora=timezone.now())
        nota.save()
    return nota


def transmitir_automaticamente(venda, *, usuario):
    """Envio logo após finalizar a venda. Nunca levanta erro: a venda já está
    registrada, e qualquer falha deixa a nota pendente (com a mensagem) para reenvio."""
    nota = NotaFiscal.objects.filter(venda=venda).first()
    if nota is None or nota.status not in NotaFiscal.STATUS_PENDENTES or nota.status == Status.REJEITADA:
        return nota
    try:
        return transmitir_nfce(nota_id=nota.pk, usuario=usuario)
    except RegraNegocioError as erro:  # inclui 409 e 502: a venda segue normalmente
        logger.info("NFC-e da venda #%s ficou pendente: %s", venda.pk, getattr(erro, "codigo", "erro"))
        return NotaFiscal.objects.get(pk=nota.pk)


def transmitir_pendentes(*, usuario, limite=LIMITE_LOTE):
    """Reenvia as notas pendentes mais antigas (até `limite`). Rejeitadas ficam de fora:
    precisam de correção (ex.: NCM) e são reenviadas uma a uma. Devolve um resumo."""
    agora = timezone.now()
    candidatas = (
        NotaFiscal.objects.filter(
            status__in=[Status.PENDENTE, Status.ERRO_COMUNICACAO, Status.PROCESSANDO],
            venda__status=Venda.Status.FINALIZADA,
        )
        .exclude(status=Status.PROCESSANDO, solicitada_em__gt=agora - TEMPO_MAXIMO_PROCESSANDO)
        .order_by("criada_em", "id")
        .values_list("pk", flat=True)
    )
    ids = list(candidatas[:limite])
    resumo = {"processadas": 0, "autorizadas": 0, "rejeitadas": 0, "pendentes": 0}
    for nota_id in ids:
        resumo["processadas"] += 1
        try:
            nota = transmitir_nfce(nota_id=nota_id, usuario=usuario)
        except ServicoExternoError:
            resumo["pendentes"] += 1
            break  # Focus fora do ar: não adianta insistir nas demais agora
        except RegraNegocioError:
            resumo["pendentes"] += 1
            continue
        if nota.status == Status.AUTORIZADA:
            resumo["autorizadas"] += 1
        elif nota.status == Status.REJEITADA:
            resumo["rejeitadas"] += 1
        else:
            resumo["pendentes"] += 1
    resumo["restantes"] = NotaFiscal.objects.filter(
        status__in=NotaFiscal.STATUS_PENDENTES, venda__status=Venda.Status.FINALIZADA
    ).count()
    return resumo


# --- Cancelamento -------------------------------------------------------------------------


def _erro_prazo(nota):
    limite = timezone.localtime(nota.cancelavel_ate)
    return ConflitoError(
        "A NFC-e desta venda já foi enviada à SEFAZ e o prazo de cancelamento (30 minutos após a autorização) "
        f"terminou às {limite:%H:%M} de {limite:%d/%m/%Y}. A venda não pode mais ser cancelada.",
        codigo="nota_fiscal_nao_cancelada",
    )


def cancelar_nota_da_venda(venda, *, justificativa):
    """Chamado DENTRO da transação do cancelamento da venda. Nota nunca autorizada é
    descartada (não vai mais à SEFAZ); nota autorizada é cancelada na Focus se ainda
    estiver no prazo de 30 minutos. Se não der, levanta erro e a venda não é cancelada."""
    nota = NotaFiscal.objects.select_for_update().filter(venda=venda).first()
    if nota is None or nota.status in (Status.CANCELADA, Status.DESCARTADA):
        return nota
    agora = timezone.now()

    if nota.status in (Status.PENDENTE, Status.REJEITADA):  # nunca autorizada: só descarta
        nota.status = Status.DESCARTADA
        nota.mensagem = "Venda cancelada antes da autorização: a NFC-e não será enviada."
        nota.save()
        return nota

    if nota.status == Status.AUTORIZADA and not nota.cancelavel:
        raise _erro_prazo(nota)  # regra conferida aqui, antes de qualquer chamada externa

    try:
        provedor = focus_nfe.obter_provedor()
        if nota.status in (Status.PROCESSANDO, Status.ERRO_COMUNICACAO):
            # Resultado incerto: descobre se a nota existe antes de decidir.
            _aplicar(nota, provedor.consultar_nfce(nota.referencia), agora=agora)
            if nota.status == Status.PROCESSANDO:
                raise ConflitoError(
                    "A NFC-e desta venda ainda está em processamento na SEFAZ. Aguarde e tente cancelar de novo.",
                    codigo="nota_em_processamento",
                )
            if nota.status == Status.CANCELADA:
                nota.save()
                return nota
            if nota.status != Status.AUTORIZADA:  # não existe nota na SEFAZ: descarta
                nota.status = Status.DESCARTADA
                nota.chave = None
                nota.mensagem = "Venda cancelada antes da autorização: a NFC-e não será enviada."
                nota.save()
                return nota
            if not nota.cancelavel:
                raise _erro_prazo(nota)

        justificativa = justificativa[:255]
        resposta = provedor.cancelar_nfce(nota.referencia, justificativa)
        if resposta.status != "cancelado":
            # Pode já ter sido cancelada numa tentativa anterior que não chegou a gravar aqui.
            consulta = provedor.consultar_nfce(nota.referencia)
            if consulta.status != "cancelado":
                raise ConflitoError(
                    "A NFC-e desta venda não pôde ser cancelada, então a venda também não foi: "
                    f"{resposta.mensagem or 'recusado pela SEFAZ'}",
                    codigo="nota_fiscal_nao_cancelada",
                )
    except FocusIndisponivelError as erro:
        raise ServicoExternoError(
            f"{erro} A venda não foi cancelada, porque a NFC-e precisa ser cancelada antes. Tente de novo.",
            codigo="focus_nfe_indisponivel",
        ) from erro

    nota.status = Status.CANCELADA
    nota.cancelada_em = timezone.now()
    nota.justificativa_cancelamento = justificativa
    nota.mensagem = (resposta.mensagem or "NFC-e cancelada.")[:500]
    nota.save()
    return nota
