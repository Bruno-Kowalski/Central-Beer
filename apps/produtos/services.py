"""Regras de negócio de categorias e produtos.

As views só validam o formato da entrada (serializers) e chamam estas funções.
`estoque_atual_unidades` nunca é alterado aqui: isso é papel dos services de
estoque e de vendas.
"""

from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from apps.core.exceptions import ConflitoError, RegraNegocioError

from .models import Categoria, Produto

CAMPOS_EDITAVEIS_PRODUTO = {
    "categoria",
    "codigo_interno",
    "codigo_barras",
    "nome",
    "marca",
    "apresentacao",
    "ncm",
    "preco_unitario_centavos",
    "unidades_por_caixa",
    "estoque_minimo_unidades",
    "ativo",
}


# ---------------------------------------------------------------------------
# Categoria
# ---------------------------------------------------------------------------


def _validar_nome_categoria_unico(nome, ignorar_id=None):
    duplicada = Categoria.objects.filter(nome__iexact=nome)
    if ignorar_id is not None:
        duplicada = duplicada.exclude(pk=ignorar_id)
    if duplicada.exists():
        raise RegraNegocioError(
            "Já existe uma categoria com este nome.",
            codigo="categoria_duplicada",
            erros={"nome": ["Já existe uma categoria com este nome."]},
        )


def _salvar_categoria(categoria, update_fields=None):
    try:
        with transaction.atomic():
            categoria.save(update_fields=update_fields)
    except IntegrityError as exc:  # corrida: duas requisições passaram pela validação ao mesmo tempo
        raise ConflitoError(
            "Já existe uma categoria com este nome.",
            codigo="categoria_duplicada",
            erros={"nome": ["Já existe uma categoria com este nome."]},
        ) from exc
    return categoria


@transaction.atomic
def criar_categoria(*, nome, ativo=True):
    """Cria uma categoria com nome único (sem diferenciar maiúsculas)."""
    nome = nome.strip()
    _validar_nome_categoria_unico(nome)
    return _salvar_categoria(Categoria(nome=nome, ativo=ativo))


@transaction.atomic
def atualizar_categoria(categoria, **dados):
    """Atualiza nome e/ou situação de uma categoria."""
    if "nome" in dados:
        dados["nome"] = dados["nome"].strip()
        _validar_nome_categoria_unico(dados["nome"], ignorar_id=categoria.pk)
    for campo, valor in dados.items():
        setattr(categoria, campo, valor)
    return _salvar_categoria(categoria, update_fields=list(dados) or None)


def excluir_categoria(categoria):
    """Exclui a categoria se nenhum produto a usar; senão, orienta a inativar."""
    try:
        categoria.delete()
    except ProtectedError as exc:
        raise ConflitoError(
            "A categoria possui produtos vinculados e não pode ser excluída. Inative-a.",
            codigo="categoria_com_produtos",
        ) from exc


# ---------------------------------------------------------------------------
# Produto
# ---------------------------------------------------------------------------


def _normalizar(dados):
    dados = dict(dados)
    for campo in ("codigo_interno", "nome", "marca", "apresentacao"):
        if isinstance(dados.get(campo), str):
            dados[campo] = dados[campo].strip()
    if "codigo_barras" in dados:
        codigo = (dados["codigo_barras"] or "").strip()
        dados["codigo_barras"] = codigo or None  # vazio vira NULL (unicidade só quando informado)
    if "ncm" in dados:
        dados["ncm"] = "".join(c for c in (dados["ncm"] or "") if c.isdigit())  # aceita "2203.00.00"
    return dados


def _validar_categoria_ativa(categoria, produto=None):
    # Permite manter a categoria atual mesmo que ela tenha sido inativada depois.
    if produto is not None and produto.categoria_id == categoria.pk:
        return
    if not categoria.ativo:
        raise RegraNegocioError(
            "A categoria selecionada está inativa.",
            codigo="categoria_inativa",
            erros={"categoria": ["A categoria selecionada está inativa."]},
        )


def _validar_codigos_unicos(dados, ignorar_id=None):
    outros = Produto.objects.all()
    if ignorar_id is not None:
        outros = outros.exclude(pk=ignorar_id)
    erros = {}
    if dados.get("codigo_interno") and outros.filter(codigo_interno__iexact=dados["codigo_interno"]).exists():
        erros["codigo_interno"] = ["Já existe um produto com este código interno."]
    if dados.get("codigo_barras") and outros.filter(codigo_barras=dados["codigo_barras"]).exists():
        erros["codigo_barras"] = ["Já existe um produto com este código de barras."]
    if erros:
        raise RegraNegocioError(
            "Código já utilizado por outro produto.", codigo="codigo_duplicado", erros=erros
        )


def _salvar(produto):
    try:
        with transaction.atomic():
            produto.save()
    except IntegrityError as exc:  # corrida entre duas requisições simultâneas
        raise ConflitoError(
            "Não foi possível salvar: código já utilizado por outro produto.",
            codigo="codigo_duplicado",
        ) from exc
    return produto


@transaction.atomic
def criar_produto(**dados):
    """Cadastra um produto. O estoque começa em 0 e só muda por movimentações."""
    dados = _normalizar(dados)
    desconhecidos = set(dados) - CAMPOS_EDITAVEIS_PRODUTO
    if desconhecidos:
        raise ValueError(f"Campos não editáveis: {sorted(desconhecidos)}")
    _validar_categoria_ativa(dados["categoria"])
    _validar_codigos_unicos(dados)
    return _salvar(Produto(**dados))


@transaction.atomic
def atualizar_produto(produto, **dados):
    """Atualiza os dados cadastrais (nunca o saldo de estoque)."""
    dados = _normalizar(dados)
    desconhecidos = set(dados) - CAMPOS_EDITAVEIS_PRODUTO
    if desconhecidos:
        raise ValueError(f"Campos não editáveis: {sorted(desconhecidos)}")
    if "categoria" in dados:
        _validar_categoria_ativa(dados["categoria"], produto)
    _validar_codigos_unicos(dados, ignorar_id=produto.pk)
    for campo, valor in dados.items():
        setattr(produto, campo, valor)
    return _salvar(produto)


def excluir_produto(produto):
    """Exclui o produto se não houver histórico (vendas/movimentações); senão, orienta a inativar."""
    try:
        with transaction.atomic():
            produto.delete()
    except ProtectedError as exc:
        raise ConflitoError(
            "O produto possui histórico de vendas ou de estoque e não pode ser excluído. Inative-o.",
            codigo="produto_com_historico",
        ) from exc
