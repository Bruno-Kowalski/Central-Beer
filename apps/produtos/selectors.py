"""Consultas de leitura de categorias e produtos."""

from .models import Categoria, Produto


def listar_categorias():
    return Categoria.objects.all()


def listar_produtos():
    return Produto.objects.select_related("categoria")


def buscar_produto_ativo_por_codigo_barras(codigo):
    """Produto ativo pelo código de barras (atalho do PDV); None se não existir."""
    codigo = (codigo or "").strip()
    if not codigo:
        return None
    return listar_produtos().ativos().filter(codigo_barras=codigo).first()
