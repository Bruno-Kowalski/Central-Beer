from io import StringIO

from django.core.management import call_command
from django.test import TestCase

from apps.caixa.models import Caixa
from apps.estoque.models import MovimentacaoEstoque
from apps.integracoes.models import NotaFiscal
from apps.produtos.models import Categoria, Produto
from apps.usuarios.models import Usuario
from apps.vendas.models import Venda


def rodar(*args):
    saida = StringIO()
    call_command("seed_demo", *args, stdout=saida)
    return saida.getvalue()


class SeedDemoTests(TestCase):
    def test_cria_dados_basicos(self):
        saida = rodar("--senha", "Senha-Demo-123")
        self.assertEqual(Usuario.objects.filter(username__in=["admin.demo", "atendente.demo"]).count(), 2)
        self.assertTrue(Usuario.objects.get(username="admin.demo").is_staff)
        self.assertEqual(Categoria.objects.count(), 6)
        self.assertEqual(Produto.objects.count(), 12)
        self.assertEqual(MovimentacaoEstoque.objects.filter(tipo="ENTRADA").count(), 12)
        self.assertTrue(Produto.objects.abaixo_do_minimo().exists())
        self.assertFalse(Venda.objects.exists())
        self.assertNotIn("Senha gerada", saida)
        self.assertTrue(self.client.login(username="admin.demo", password="Senha-Demo-123"))
        self.assertFalse(Produto.objects.filter(ncm="").exists())  # todos prontos para emitir NFC-e

    def test_completa_ncm_de_banco_antigo_sem_sobrescrever(self):
        rodar("--senha", "Senha-Demo-123")
        Produto.objects.filter(codigo_interno="CERV-001").update(ncm="")
        Produto.objects.filter(codigo_interno="CERV-002").update(ncm="22029900")  # informado pelo admin
        rodar()
        self.assertEqual(Produto.objects.get(codigo_interno="CERV-001").ncm, "22030000")
        self.assertEqual(Produto.objects.get(codigo_interno="CERV-002").ncm, "22029900")

    def test_e_idempotente(self):
        rodar("--senha", "Senha-Demo-123", "--com-vendas")
        rodar("--senha", "Outra-Senha-999", "--com-vendas")
        self.assertEqual(Produto.objects.count(), 12)
        self.assertEqual(MovimentacaoEstoque.objects.filter(tipo="ENTRADA").count(), 12)
        self.assertEqual(Venda.objects.count(), 6)
        self.assertEqual(Caixa.objects.count(), 1)
        # A senha de quem já existia não muda.
        self.assertTrue(self.client.login(username="admin.demo", password="Senha-Demo-123"))

    def test_com_vendas(self):
        rodar("--senha", "Senha-Demo-123", "--com-vendas")
        self.assertEqual(Venda.objects.filter(status="FINALIZADA").count(), 5)
        self.assertEqual(Venda.objects.filter(status="CANCELADA").count(), 1)
        caixa = Caixa.objects.get()
        self.assertEqual(caixa.status, "ABERTO")
        self.assertEqual(caixa.movimentacoes.count(), 1)
        # Estorno do cancelamento devolveu o suco ao estoque.
        self.assertEqual(Produto.objects.get(codigo_interno="SUCO-001").estoque_atual_unidades, 30)
        # Mesmo fluxo do PDV (modo simulado): 5 NFC-e autorizadas e a da venda cancelada também cancelada.
        self.assertEqual(NotaFiscal.objects.filter(status="AUTORIZADA").count(), 5)
        self.assertEqual(NotaFiscal.objects.filter(status="CANCELADA").count(), 1)

    def test_gera_senha_quando_nao_informada(self):
        saida = rodar()
        self.assertIn("Senha gerada", saida)
