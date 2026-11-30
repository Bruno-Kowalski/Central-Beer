"""Regras de negócio de vendas: finalização transacional e cancelamento com estorno.

Ordem de bloqueio (evita deadlock): caixa → venda → produtos (por id).
"""

from collections import Counter

from django.contrib.auth import authenticate, get_user_model
from django.core import signing
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.caixa import selectors as caixa_selectors
from apps.caixa.models import Caixa
from apps.caixa.services import bloquear_caixa_aberto
from apps.core.choices import FormaPagamento, ModoQuantidade, converter_para_unidades
from apps.core.exceptions import AutorizacaoNegadaError, ConflitoError, RegraNegocioError
from apps.core.permissions import eh_administrador
from apps.estoque.models import MovimentacaoEstoque
from apps.estoque.services import aplicar_movimentacao
from apps.integracoes import services as integracoes_services
from apps.produtos.models import Produto

from .models import ItemVenda, Pagamento, Venda

TipoEstoque = MovimentacaoEstoque.Tipo


def _erro(mensagem, codigo, campo=None, detalhes=None):
    erros = {campo: detalhes or [mensagem]} if campo else {}
    return RegraNegocioError(mensagem, codigo=codigo, erros=erros)


# ---------------------------------------------------------------------------
# Desconto (autorizado por administrador)
# ---------------------------------------------------------------------------

SALT_DESCONTO = "centralbeer.vendas.desconto"
VALIDADE_AUTORIZACAO_DESCONTO = 15 * 60  # segundos
TIPO_VALOR, TIPO_PERCENTUAL = "VALOR", "PERCENTUAL"
# VALOR em centavos; PERCENTUAL em centésimos de ponto percentual (1000 = 10,00%).
PERCENTUAL_MAXIMO = 10000


def calcular_desconto(subtotal, tipo, valor):
    """Desconto em centavos sobre o subtotal (percentual arredondado ao centavo mais próximo)."""
    if tipo == TIPO_PERCENTUAL:
        return (subtotal * valor + PERCENTUAL_MAXIMO // 2) // PERCENTUAL_MAXIMO
    return valor


def _normalizar_desconto(tipo, valor, motivo):
    motivo = (motivo or "").strip()
    if tipo not in (TIPO_VALOR, TIPO_PERCENTUAL):
        raise _erro("Tipo de desconto inválido.", "desconto_invalido", "desconto")
    if isinstance(valor, bool) or not isinstance(valor, int) or valor <= 0:
        raise _erro("Informe um desconto maior que zero.", "desconto_invalido", "desconto")
    if tipo == TIPO_PERCENTUAL and valor >= PERCENTUAL_MAXIMO:
        raise _erro("O desconto percentual precisa ser menor que 100%.", "desconto_invalido", "desconto")
    if not motivo:
        raise _erro("Informe o motivo do desconto.", "motivo_desconto_obrigatorio", "motivo")
    return tipo, valor, motivo[:255]


def autorizar_desconto(*, usuario, tipo, valor, motivo, autorizador_username=None, autorizador_senha=None):
    """Confere a senha do administrador UMA vez e devolve uma autorização assinada
    (válida por 15 min, só para este atendente e este desconto). Assim a senha não
    viaja de novo na finalização. Administrador logado autoriza o próprio desconto."""
    tipo, valor, motivo = _normalizar_desconto(tipo, valor, motivo)
    autorizador = _resolver_autorizador(usuario, autorizador_username, autorizador_senha)
    dados = {"u": usuario.pk, "a": autorizador.pk, "t": tipo, "v": valor, "m": motivo}
    return signing.dumps(dados, salt=SALT_DESCONTO), autorizador


def _conferir_autorizacao_desconto(usuario, desconto):
    """Valida a autorização enviada na finalização. Qualquer mudança no desconto depois
    de autorizado (tipo, valor ou motivo) invalida a assinatura."""
    tipo, valor, motivo = _normalizar_desconto(desconto.get("tipo"), desconto.get("valor"), desconto.get("motivo"))
    try:
        dados = signing.loads(desconto.get("autorizacao") or "", salt=SALT_DESCONTO,
                              max_age=VALIDADE_AUTORIZACAO_DESCONTO)
    except signing.SignatureExpired as erro:
        raise AutorizacaoNegadaError(
            "A autorização do desconto expirou (15 minutos). Peça a senha do administrador de novo.",
            codigo="autorizacao_desconto_expirada",
        ) from erro
    except signing.BadSignature as erro:
        raise AutorizacaoNegadaError("Autorização do desconto inválida.", codigo="autorizacao_desconto_invalida") from erro
    if not isinstance(dados, dict) or {k: dados.get(k) for k in ("u", "t", "v", "m")} != {
        "u": usuario.pk, "t": tipo, "v": valor, "m": motivo
    }:
        raise AutorizacaoNegadaError(
            "O desconto mudou depois de autorizado. Peça a autorização do administrador de novo.",
            codigo="autorizacao_desconto_invalida",
        )
    autorizador = get_user_model().objects.filter(pk=dados.get("a")).first()
    if autorizador is None or not eh_administrador(autorizador):
        raise AutorizacaoNegadaError(
            "O administrador que autorizou o desconto não está mais ativo.", codigo="autorizacao_desconto_invalida"
        )
    return autorizador, tipo, valor, motivo


# ---------------------------------------------------------------------------
# Finalização
# ---------------------------------------------------------------------------


def _validar_pagamentos(pagamentos):
    """Exige ao menos um pagamento. Não há limite de formas e a mesma forma pode
    se repetir (pagamento parcelado em vários lançamentos até zerar o total)."""
    if not pagamentos:
        raise _erro("Informe ao menos um pagamento.", "pagamento_obrigatorio", "pagamentos")


def _bloquear_produtos(ids):
    """Bloqueia os produtos em ordem de id (evita deadlock entre vendas simultâneas)."""
    produtos = {p.pk: p for p in Produto.objects.select_for_update().filter(pk__in=ids).order_by("pk")}
    faltando = sorted(set(ids) - set(produtos))
    if faltando:
        raise _erro(
            "Produto não encontrado.",
            "produto_nao_encontrado",
            "itens",
            [f"Produto {pid} não encontrado." for pid in faltando],
        )
    return produtos


def _montar_itens(itens, produtos):
    """Calcula baixa em unidades, snapshot de preço/fator e subtotal de cada item."""
    montados = []
    for item in itens:
        produto = produtos[item["produto_id"]]
        if not produto.ativo:
            raise _erro(f"O produto {produto.nome} está inativo.", "produto_inativo", "itens")
        modo = item.get("modo_venda", ModoQuantidade.UNIDADE)
        unidades = converter_para_unidades(item["quantidade"], modo, produto.unidades_por_caixa)
        montados.append(
            {
                "produto": produto,
                "modo_venda": modo,
                "quantidade": item["quantidade"],
                "unidades_por_caixa_snapshot": produto.unidades_por_caixa,
                "quantidade_unidades_baixadas": unidades,
                "preco_unitario_centavos_snapshot": produto.preco_unitario_centavos,
                "subtotal_centavos": unidades * produto.preco_unitario_centavos,
            }
        )
    return montados


def _validar_estoque(montados):
    """Soma as unidades pedidas por produto (o mesmo produto pode vir por unidade e por caixa)."""
    necessario = Counter()
    produtos = {}
    for item in montados:
        produtos[item["produto"].pk] = item["produto"]
        necessario[item["produto"].pk] += item["quantidade_unidades_baixadas"]
    faltas = [
        f"{produto.nome}: disponível {produto.estoque_atual_unidades} unidade(s), solicitado {necessario[pid]}."
        for pid, produto in produtos.items()
        if necessario[pid] > produto.estoque_atual_unidades
    ]
    if faltas:
        raise RegraNegocioError(
            "Estoque insuficiente para concluir a venda.", codigo="estoque_insuficiente", erros={"itens": faltas}
        )


def _montar_pagamentos(pagamentos, total):
    """Valida a soma (= total) e calcula o troco (somente em dinheiro)."""
    montados = []
    for pagamento in pagamentos:
        forma = pagamento["forma"]
        aplicado = pagamento["valor_aplicado_centavos"]
        recebido = pagamento.get("valor_recebido_centavos")
        if forma == FormaPagamento.DINHEIRO:
            recebido = aplicado if recebido is None else recebido
            if recebido < aplicado:
                raise _erro(
                    "O valor recebido em dinheiro não pode ser menor que o valor aplicado.",
                    "valor_recebido_insuficiente",
                    "pagamentos",
                )
            troco = recebido - aplicado
        else:
            if recebido is not None:
                raise _erro(
                    "Valor recebido e troco só se aplicam ao pagamento em dinheiro.",
                    "troco_somente_dinheiro",
                    "pagamentos",
                )
            troco = 0
        montados.append(
            {"forma": forma, "valor_aplicado_centavos": aplicado, "valor_recebido_centavos": recebido,
             "troco_centavos": troco}
        )

    soma = sum(p["valor_aplicado_centavos"] for p in montados)
    if soma != total:
        raise RegraNegocioError(
            f"A soma dos pagamentos ({soma} centavos) difere do total da venda ({total} centavos).",
            codigo="pagamento_divergente",
            erros={"pagamentos": [f"Soma dos pagamentos: {soma}; total da venda: {total}."]},
        )
    return montados


def _venda_existente(operacao_uid, usuario):
    venda = Venda.objects.filter(operacao_uid=operacao_uid).first()
    if venda is not None and venda.atendente_id != usuario.pk:
        raise ConflitoError(
            "Este identificador de operação já foi usado por outro usuário.", codigo="operacao_uid_em_uso"
        )
    return venda


def finalizar_venda(*, usuario, operacao_uid, itens, pagamentos, desconto=None):
    """Registra uma venda numa única transação: venda, itens, pagamentos e
    baixas de estoque. Qualquer erro desfaz tudo.

    Idempotente por `operacao_uid`: se a mesma operação chegar de novo
    (reenvio, duplo clique), devolve a venda já registrada.

    Retorna `(venda, criada)`.
    """
    operacao_uid = (operacao_uid or "").strip()
    if not operacao_uid:
        raise _erro("Informe o identificador da operação.", "operacao_uid_obrigatorio", "operacao_uid")

    existente = _venda_existente(operacao_uid, usuario)
    if existente is not None:
        return existente, False

    if not itens:
        raise _erro("A venda precisa ter ao menos um item.", "venda_sem_itens", "itens")
    _validar_pagamentos(pagamentos)
    if desconto:
        autorizador_desconto, tipo_desconto, valor_desconto, motivo_desconto = _conferir_autorizacao_desconto(
            usuario, desconto
        )
    else:
        autorizador_desconto = motivo_desconto = None

    try:
        with transaction.atomic():
            caixa = bloquear_caixa_aberto()
            produtos = _bloquear_produtos({item["produto_id"] for item in itens})
            montados = _montar_itens(itens, produtos)
            _validar_estoque(montados)

            subtotal = sum(item["subtotal_centavos"] for item in montados)  # sempre recalculado no servidor
            if subtotal <= 0:
                raise _erro("O total da venda deve ser maior que zero.", "total_invalido", "itens")
            desconto_centavos = calcular_desconto(subtotal, tipo_desconto, valor_desconto) if desconto else 0
            if desconto and desconto_centavos <= 0:
                raise _erro("O desconto arredondado ficou em R$ 0,00.", "desconto_invalido", "desconto")
            if desconto_centavos >= subtotal:
                raise _erro("O desconto não pode zerar a venda.", "desconto_invalido", "desconto")
            total = subtotal - desconto_centavos
            pagamentos_montados = _montar_pagamentos(pagamentos, total)

            venda = Venda.objects.create(
                caixa=caixa,
                atendente=usuario,
                operacao_uid=operacao_uid,
                realizada_em=timezone.now(),
                status=Venda.Status.FINALIZADA,
                subtotal_centavos=subtotal,
                desconto_centavos=desconto_centavos,
                autorizador_desconto=autorizador_desconto,
                motivo_desconto=motivo_desconto,
                total_centavos=total,
            )
            ItemVenda.objects.bulk_create([ItemVenda(venda=venda, **item) for item in montados])
            Pagamento.objects.bulk_create([Pagamento(venda=venda, **p) for p in pagamentos_montados])

            for item in montados:
                aplicar_movimentacao(
                    item["produto"],
                    usuario=usuario,
                    tipo=TipoEstoque.VENDA,
                    quantidade_unidades=item["quantidade_unidades_baixadas"],
                    motivo=f"Venda #{venda.pk}",
                    venda=venda,
                )
            # A NFC-e nasce com a venda (pendente); a view a transmite logo após o commit.
            integracoes_services.preparar_nfce(venda, usuario=usuario)
    except IntegrityError:
        # Corrida: duas requisições com o mesmo operacao_uid ao mesmo tempo.
        existente = _venda_existente(operacao_uid, usuario)
        if existente is not None:
            return existente, False
        raise

    return venda, True


# ---------------------------------------------------------------------------
# Cancelamento
# ---------------------------------------------------------------------------


def _resolver_autorizador(usuario, username, senha):
    """Administrador autoriza o próprio cancelamento; atendente precisa das
    credenciais de um administrador ativo."""
    if eh_administrador(usuario):
        return usuario
    if not username or not senha:
        raise AutorizacaoNegadaError(
            "O cancelamento exige autorização de um administrador. Informe usuário e senha do administrador.",
            codigo="autorizacao_obrigatoria",
            erros={"autorizador_username": ["Obrigatório para atendentes."],
                   "autorizador_senha": ["Obrigatório para atendentes."]},
        )
    autorizador = authenticate(username=username, password=senha)
    if autorizador is None or not eh_administrador(autorizador):
        raise AutorizacaoNegadaError(
            "Autorização negada: credenciais inválidas ou usuário sem perfil de administrador.",
            codigo="autorizacao_negada",
        )
    return autorizador


@transaction.atomic
def cancelar_venda(*, venda_id, usuario, motivo, autorizador_username=None, autorizador_senha=None):
    """Cancela integralmente uma venda FINALIZADA do caixa aberto: estorna o
    estoque item a item e preserva a venda original com os dados do cancelamento."""
    motivo = (motivo or "").strip()
    if not motivo:
        raise _erro("Informe o motivo do cancelamento.", "motivo_obrigatorio", "motivo")

    autorizador = _resolver_autorizador(usuario, autorizador_username, autorizador_senha)

    caixa_id = Venda.objects.filter(pk=venda_id).values_list("caixa_id", flat=True).first()
    if caixa_id is None:
        raise _erro("Venda não encontrada.", "venda_nao_encontrada")
    caixa = Caixa.objects.select_for_update().get(pk=caixa_id)
    venda = Venda.objects.select_for_update().get(pk=venda_id)

    if venda.status == Venda.Status.CANCELADA:
        raise ConflitoError("Esta venda já foi cancelada.", codigo="venda_ja_cancelada")
    if not caixa.aberto:
        raise ConflitoError(
            "Só é possível cancelar vendas do caixa aberto: o caixa desta venda já foi fechado.",
            codigo="caixa_fechado",
        )

    # Devolver dinheiro ao cliente não pode deixar o caixa com saldo negativo.
    dinheiro_da_venda = sum(
        p.valor_aplicado_centavos for p in venda.pagamentos.all() if p.forma == FormaPagamento.DINHEIRO
    )
    disponivel = caixa_selectors.resumo_caixa(caixa).dinheiro_esperado_centavos
    if dinheiro_da_venda > disponivel:
        raise RegraNegocioError(
            "Dinheiro insuficiente no caixa para devolver o valor desta venda.",
            codigo="dinheiro_insuficiente",
        )

    # Decisão do usuário: a NFC-e autorizada é cancelada primeiro; se a Focus recusar
    # (prazo de 30 min, indisponibilidade), o erro reverte tudo e a venda não é cancelada.
    integracoes_services.cancelar_nota_da_venda(
        venda, justificativa=f"Cancelamento da venda #{venda.pk}: {motivo}"
    )

    itens = list(venda.itens.all())
    produtos = {p.pk: p for p in Produto.objects.select_for_update().filter(
        pk__in={i.produto_id for i in itens}).order_by("pk")}
    for item in itens:
        aplicar_movimentacao(
            produtos[item.produto_id],
            usuario=usuario,
            tipo=TipoEstoque.ESTORNO,
            quantidade_unidades=item.quantidade_unidades_baixadas,
            motivo=f"Cancelamento da venda #{venda.pk}: {motivo}"[:255],
            venda=venda,
        )

    venda.status = Venda.Status.CANCELADA
    venda.cancelada_em = timezone.now()
    venda.autorizador_cancelamento = autorizador
    venda.motivo_cancelamento = motivo
    venda.save(update_fields=["status", "cancelada_em", "autorizador_cancelamento", "motivo_cancelamento"])
    return venda
