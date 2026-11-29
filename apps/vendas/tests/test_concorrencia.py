"""Testes de concorrência real (requisições simultâneas, cada uma com sua conexão).

Só rodam em PostgreSQL: o SQLite serializa toda escrita e ignora
SELECT ... FOR UPDATE, então não exercita os bloqueios de linha.
"""

import threading
import unittest
import uuid

from django.db import connection, connections
from django.test import TransactionTestCase

from apps.caixa import services as caixa_services
from apps.caixa.models import Caixa
from apps.core.exceptions import RegraNegocioError
from apps.estoque import services as estoque_services
from apps.produtos.models import Categoria, Produto
from apps.usuarios.models import Usuario
from apps.vendas import services
from apps.vendas.models import Venda


def executar_em_paralelo(funcoes):
    """Executa as funções ao mesmo tempo e devolve [(resultado, erro)] na mesma ordem."""
    barreira = threading.Barrier(len(funcoes))
    resultados = [None] * len(funcoes)

    def rodar(indice, funcao):
        try:
            barreira.wait()
            resultados[indice] = (funcao(), None)
        except Exception as exc:  # noqa: BLE001 - o teste inspeciona o erro
            resultados[indice] = (None, exc)
        finally:
            connections.close_all()

    threads = [threading.Thread(target=rodar, args=(i, f)) for i, f in enumerate(funcoes)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    return resultados


@unittest.skipUnless(connection.vendor == "postgresql", "requer PostgreSQL (bloqueio de linha real)")
class ConcorrenciaTests(TransactionTestCase):
    def setUp(self):
        self.admin = Usuario.objects.create_user(
            "admin", "Ana Admin", "Senha-Forte-123", perfil=Usuario.Perfil.ADMINISTRADOR
        )
        self.atendentes = [
            Usuario.objects.create_user(f"atendente{i}", f"Atendente {i}", "Senha-Forte-123") for i in range(4)
        ]
        categoria = Categoria.objects.create(nome="Cervejas")
        self.produto = Produto.objects.create(
            categoria=categoria, codigo_interno="CERV-001", nome="Cerveja", preco_unitario_centavos=500
        )

    def _vender_uma(self, usuario, operacao_uid=None):
        return lambda: services.finalizar_venda(
            usuario=usuario,
            operacao_uid=operacao_uid or str(uuid.uuid4()),
            itens=[{"produto_id": self.produto.id, "quantidade": 1}],
            pagamentos=[{"forma": "PIX", "valor_aplicado_centavos": 500}],
        )

    def test_ultima_unidade_vendida_uma_unica_vez(self):
        estoque_services.registrar_entrada(produto_id=self.produto.id, usuario=self.admin, quantidade=1)
        Caixa.objects.create(operador_abertura=self.admin, valor_inicial_centavos=0)

        resultados = executar_em_paralelo([self._vender_uma(u) for u in self.atendentes])

        sucessos = [r for r, erro in resultados if erro is None]
        erros = [erro for _, erro in resultados if erro is not None]
        self.assertEqual(len(sucessos), 1, erros)
        self.assertEqual(len(erros), 3)
        self.assertTrue(all(isinstance(e, RegraNegocioError) and e.codigo == "estoque_insuficiente" for e in erros))
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.estoque_atual_unidades, 0)
        self.assertEqual(Venda.objects.count(), 1)

    def test_vendas_simultaneas_nao_perdem_baixa(self):
        estoque_services.registrar_entrada(produto_id=self.produto.id, usuario=self.admin, quantidade=10)
        Caixa.objects.create(operador_abertura=self.admin, valor_inicial_centavos=0)

        resultados = executar_em_paralelo([self._vender_uma(u) for u in self.atendentes])

        self.assertTrue(all(erro is None for _, erro in resultados), resultados)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.estoque_atual_unidades, 6)  # 10 − 4, sem "lost update"

    def test_mesmo_operacao_uid_simultaneo_gera_uma_venda(self):
        estoque_services.registrar_entrada(produto_id=self.produto.id, usuario=self.admin, quantidade=10)
        Caixa.objects.create(operador_abertura=self.admin, valor_inicial_centavos=0)
        operacao = str(uuid.uuid4())
        atendente = self.atendentes[0]

        resultados = executar_em_paralelo([self._vender_uma(atendente, operacao) for _ in range(3)])

        self.assertTrue(all(erro is None for _, erro in resultados), resultados)
        ids = {venda.pk for (venda, _criada), _ in resultados}
        self.assertEqual(len(ids), 1)
        self.assertEqual(sum(criada for (_venda, criada), _ in resultados), 1)
        self.produto.refresh_from_db()
        self.assertEqual(self.produto.estoque_atual_unidades, 9)

    def test_dois_caixas_abertos_ao_mesmo_tempo(self):
        resultados = executar_em_paralelo(
            [lambda u=u: caixa_services.abrir_caixa(usuario=u, valor_inicial_centavos=0) for u in self.atendentes]
        )
        sucessos = [r for r, erro in resultados if erro is None]
        self.assertEqual(len(sucessos), 1, resultados)
        self.assertEqual(Caixa.objects.filter(status=Caixa.Status.ABERTO).count(), 1)
