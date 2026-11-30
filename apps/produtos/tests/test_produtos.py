from unittest import mock

from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.produtos.models import Categoria, Produto
from apps.usuarios.models import Usuario

URL_CATEGORIAS = "/api/v1/categorias/"
URL_PRODUTOS = "/api/v1/produtos/"


class BaseAPITest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = Usuario.objects.create_user(
            "admin", "Ana Admin", "Senha-Forte-123", perfil=Usuario.Perfil.ADMINISTRADOR
        )
        cls.atendente = Usuario.objects.create_user("atendente", "Beto Atendente", "Senha-Forte-123")
        cls.cervejas = Categoria.objects.create(nome="Cervejas")
        cls.refrigerantes = Categoria.objects.create(nome="Refrigerantes")
        cls.inativa = Categoria.objects.create(nome="Descontinuada", ativo=False)

    def setUp(self):
        cache.clear()
        self.autenticar(self.admin)

    def autenticar(self, usuario):
        if usuario is None:
            self.client.credentials()
            return
        token = RefreshToken.for_user(usuario).access_token
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")

    def criar_produto(self, **dados):
        padrao = {
            "categoria": self.cervejas,
            "codigo_interno": "CERV-001",
            "nome": "Cerveja Pilsen Lata",
            "preco_unitario_centavos": 450,
            "unidades_por_caixa": 12,
        }
        padrao.update(dados)
        return Produto.objects.create(**padrao)

    def payload_produto(self, **dados):
        padrao = {
            "categoria": self.cervejas.id,
            "codigo_interno": "CERV-100",
            "codigo_barras": "7890000000001",
            "nome": "Cerveja IPA Long Neck",
            "marca": "Marca X",
            "apresentacao": "Long neck 355 ml",
            "preco_unitario_centavos": 890,
            "unidades_por_caixa": 24,
            "estoque_minimo_unidades": 48,
        }
        padrao.update(dados)
        return padrao


class CategoriaAPITests(BaseAPITest):
    def test_lista_paginada_e_ordenada_por_nome(self):
        resposta = self.client.get(URL_CATEGORIAS)
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["count"], 3)
        self.assertEqual([c["nome"] for c in resposta.data["results"]], ["Cervejas", "Descontinuada", "Refrigerantes"])

    def test_filtros_ativo_e_busca(self):
        self.assertEqual(self.client.get(URL_CATEGORIAS, {"ativo": "true"}).data["count"], 2)
        self.assertEqual(self.client.get(URL_CATEGORIAS, {"busca": "refri"}).data["count"], 1)

    def test_admin_cria_categoria(self):
        resposta = self.client.post(URL_CATEGORIAS, {"nome": "  Destilados  "}, format="json")
        self.assertEqual(resposta.status_code, 201)
        self.assertEqual(resposta.data["nome"], "Destilados")
        self.assertTrue(resposta.data["ativo"])

    def test_nome_duplicado_sem_diferenciar_maiusculas(self):
        resposta = self.client.post(URL_CATEGORIAS, {"nome": "CERVEJAS"}, format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "categoria_duplicada")
        self.assertIn("nome", resposta.data["erros"])

    def test_nome_vazio(self):
        resposta = self.client.post(URL_CATEGORIAS, {"nome": "   "}, format="json")
        self.assertEqual(resposta.status_code, 400)

    # Corrida achada pelo OWASP ZAP (requisições em paralelo): as duas passam pela
    # validação e só o banco percebe a duplicidade. Deve virar 409, nunca 500.
    def test_corrida_ao_criar_categoria_duplicada_retorna_409(self):
        with mock.patch("apps.produtos.services._validar_nome_categoria_unico"):
            resposta = self.client.post(URL_CATEGORIAS, {"nome": "CERVEJAS"}, format="json")
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "categoria_duplicada")
        self.assertEqual(Categoria.objects.filter(nome__iexact="cervejas").count(), 1)

    def test_corrida_ao_renomear_categoria_duplicada_retorna_409(self):
        url = f"{URL_CATEGORIAS}{self.refrigerantes.id}/"
        with mock.patch("apps.produtos.services._validar_nome_categoria_unico"):
            resposta = self.client.patch(url, {"nome": "Cervejas"}, format="json")
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "categoria_duplicada")
        self.refrigerantes.refresh_from_db()
        self.assertEqual(self.refrigerantes.nome, "Refrigerantes")

    def test_renomear_para_o_proprio_nome_e_permitido(self):
        url = f"{URL_CATEGORIAS}{self.cervejas.id}/"
        resposta = self.client.patch(url, {"nome": "cervejas"}, format="json")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["nome"], "cervejas")

    def test_inativar_categoria(self):
        resposta = self.client.patch(f"{URL_CATEGORIAS}{self.refrigerantes.id}/", {"ativo": False}, format="json")
        self.assertEqual(resposta.status_code, 200)
        self.refrigerantes.refresh_from_db()
        self.assertFalse(self.refrigerantes.ativo)

    def test_excluir_categoria_sem_produtos(self):
        resposta = self.client.delete(f"{URL_CATEGORIAS}{self.refrigerantes.id}/")
        self.assertEqual(resposta.status_code, 204)
        self.assertFalse(Categoria.objects.filter(pk=self.refrigerantes.id).exists())

    def test_excluir_categoria_com_produtos_retorna_409(self):
        self.criar_produto()
        resposta = self.client.delete(f"{URL_CATEGORIAS}{self.cervejas.id}/")
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "categoria_com_produtos")
        self.assertTrue(Categoria.objects.filter(pk=self.cervejas.id).exists())

    def test_atendente_le_mas_nao_escreve(self):
        self.autenticar(self.atendente)
        self.assertEqual(self.client.get(URL_CATEGORIAS).status_code, 200)
        self.assertEqual(self.client.post(URL_CATEGORIAS, {"nome": "Nova"}, format="json").status_code, 403)
        self.assertEqual(self.client.delete(f"{URL_CATEGORIAS}{self.refrigerantes.id}/").status_code, 403)

    def test_sem_token_retorna_401(self):
        self.autenticar(None)
        self.assertEqual(self.client.get(URL_CATEGORIAS).status_code, 401)


class ProdutoCadastroTests(BaseAPITest):
    def test_admin_cadastra_produto(self):
        resposta = self.client.post(URL_PRODUTOS, self.payload_produto(), format="json")
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(resposta.data["estoque_atual_unidades"], 0)
        self.assertEqual(resposta.data["categoria_detalhe"], {"id": self.cervejas.id, "nome": "Cervejas"})
        self.assertTrue(resposta.data["abaixo_do_minimo"])

    def test_estoque_atual_e_somente_leitura(self):
        resposta = self.client.post(
            URL_PRODUTOS, self.payload_produto(estoque_atual_unidades=500), format="json"
        )
        self.assertEqual(resposta.status_code, 201)
        self.assertEqual(Produto.objects.get(pk=resposta.data["id"]).estoque_atual_unidades, 0)

        url = f"{URL_PRODUTOS}{resposta.data['id']}/"
        self.client.patch(url, {"estoque_atual_unidades": 999}, format="json")
        self.assertEqual(Produto.objects.get(pk=resposta.data["id"]).estoque_atual_unidades, 0)

    def test_codigo_interno_unico_sem_diferenciar_maiusculas(self):
        self.criar_produto(codigo_interno="CERV-100")
        resposta = self.client.post(URL_PRODUTOS, self.payload_produto(codigo_interno="cerv-100"), format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "codigo_duplicado")
        self.assertIn("codigo_interno", resposta.data["erros"])

    def test_codigo_barras_unico_quando_informado(self):
        self.criar_produto(codigo_barras="7890000000001")
        resposta = self.client.post(URL_PRODUTOS, self.payload_produto(), format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertIn("codigo_barras", resposta.data["erros"])

    def test_varios_produtos_sem_codigo_de_barras(self):
        for i, vazio in enumerate(["", None, "   "]):
            resposta = self.client.post(
                URL_PRODUTOS,
                self.payload_produto(codigo_interno=f"SEM-{i}", codigo_barras=vazio),
                format="json",
            )
            self.assertEqual(resposta.status_code, 201, resposta.data)
            self.assertIsNone(resposta.data["codigo_barras"])
        self.assertEqual(Produto.objects.filter(codigo_barras__isnull=True).count(), 3)

    def test_categoria_inativa_e_recusada(self):
        resposta = self.client.post(URL_PRODUTOS, self.payload_produto(categoria=self.inativa.id), format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["codigo"], "categoria_inativa")

    def test_produto_mantem_categoria_que_foi_inativada_depois(self):
        produto = self.criar_produto(categoria=self.inativa)
        resposta = self.client.patch(
            f"{URL_PRODUTOS}{produto.id}/", {"categoria": self.inativa.id, "nome": "Novo nome"}, format="json"
        )
        self.assertEqual(resposta.status_code, 200)

    def test_categoria_inexistente(self):
        resposta = self.client.post(URL_PRODUTOS, self.payload_produto(categoria=9999), format="json")
        self.assertEqual(resposta.status_code, 400)
        self.assertEqual(resposta.data["erros"]["categoria"], ["Categoria não encontrada."])

    def test_validacoes_de_valores(self):
        casos = {
            "preco_unitario_centavos": -1,
            "unidades_por_caixa": 0,
            "estoque_minimo_unidades": -5,
        }
        for campo, valor in casos.items():
            with self.subTest(campo=campo):
                resposta = self.client.post(URL_PRODUTOS, self.payload_produto(**{campo: valor}), format="json")
                self.assertEqual(resposta.status_code, 400)
                self.assertIn(campo, resposta.data["erros"])

    def test_campos_obrigatorios(self):
        resposta = self.client.post(URL_PRODUTOS, {}, format="json")
        self.assertEqual(resposta.status_code, 400)
        for campo in ("categoria", "codigo_interno", "nome", "preco_unitario_centavos"):
            self.assertIn(campo, resposta.data["erros"])

    def test_ncm_aceita_pontuacao_e_grava_so_digitos(self):
        resposta = self.client.post(URL_PRODUTOS, self.payload_produto(ncm="2203.00.00"), format="json")
        self.assertEqual(resposta.status_code, 201, resposta.data)
        self.assertEqual(resposta.data["ncm"], "22030000")

    def test_ncm_e_opcional_no_cadastro(self):
        resposta = self.client.post(URL_PRODUTOS, self.payload_produto(), format="json")
        self.assertEqual(resposta.status_code, 201)
        self.assertEqual(resposta.data["ncm"], "")

    def test_ncm_invalido_e_recusado_no_campo(self):
        for valor in ["123", "2203000a", "220300000"]:
            with self.subTest(valor=valor):
                resposta = self.client.post(URL_PRODUTOS, self.payload_produto(ncm=valor), format="json")
                self.assertEqual(resposta.status_code, 400)
                self.assertIn("ncm", resposta.data["erros"])

    def test_banco_recusa_ncm_fora_do_formato(self):
        produto = self.criar_produto()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Produto.objects.filter(pk=produto.pk).update(ncm="123")

    def test_preco_decimal_e_recusado(self):
        resposta = self.client.post(URL_PRODUTOS, self.payload_produto(preco_unitario_centavos=4.75), format="json")
        self.assertEqual(resposta.status_code, 400)

    def test_atualizar_e_inativar(self):
        produto = self.criar_produto()
        url = f"{URL_PRODUTOS}{produto.id}/"
        resposta = self.client.patch(url, {"preco_unitario_centavos": 500, "ativo": False}, format="json")
        self.assertEqual(resposta.status_code, 200)
        produto.refresh_from_db()
        self.assertEqual(produto.preco_unitario_centavos, 500)
        self.assertFalse(produto.ativo)

    def test_atualizar_mantendo_o_proprio_codigo(self):
        produto = self.criar_produto(codigo_barras="7890000000009")
        resposta = self.client.put(
            f"{URL_PRODUTOS}{produto.id}/",
            self.payload_produto(codigo_interno="CERV-001", codigo_barras="7890000000009"),
            format="json",
        )
        self.assertEqual(resposta.status_code, 200, resposta.data)

    def test_atendente_nao_cadastra_nem_altera(self):
        produto = self.criar_produto()
        self.autenticar(self.atendente)
        self.assertEqual(self.client.post(URL_PRODUTOS, self.payload_produto(), format="json").status_code, 403)
        self.assertEqual(self.client.patch(f"{URL_PRODUTOS}{produto.id}/", {"nome": "x"}, format="json").status_code, 403)
        self.assertEqual(self.client.delete(f"{URL_PRODUTOS}{produto.id}/").status_code, 403)


class ProdutoExclusaoTests(BaseAPITest):
    def test_excluir_produto_sem_historico(self):
        produto = self.criar_produto()
        self.assertEqual(self.client.delete(f"{URL_PRODUTOS}{produto.id}/").status_code, 204)
        self.assertFalse(Produto.objects.filter(pk=produto.id).exists())

    def test_excluir_produto_com_historico_retorna_409(self):
        produto = self.criar_produto()
        # As tabelas de histórico (itens de venda, movimentações) chegam nas próximas
        # etapas com on_delete=PROTECT; aqui simulamos o bloqueio do banco.
        with mock.patch.object(Produto, "delete", side_effect=ProtectedError("protegido", set())):
            resposta = self.client.delete(f"{URL_PRODUTOS}{produto.id}/")
        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(resposta.data["codigo"], "produto_com_historico")
        self.assertIn("Inative-o", resposta.data["detail"])
        self.assertTrue(Produto.objects.filter(pk=produto.id).exists())


class ProdutoConsultaTests(BaseAPITest):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.pilsen = Produto.objects.create(
            categoria=cls.cervejas, codigo_interno="CERV-001", codigo_barras="7891111111111",
            nome="Cerveja Pilsen", marca="Gelada", preco_unitario_centavos=450,
            estoque_atual_unidades=100, estoque_minimo_unidades=24,
        )
        cls.ipa = Produto.objects.create(
            categoria=cls.cervejas, codigo_interno="CERV-002", nome="Cerveja IPA",
            marca="Lupulada", preco_unitario_centavos=890,
            estoque_atual_unidades=10, estoque_minimo_unidades=24,
        )
        cls.cola = Produto.objects.create(
            categoria=cls.refrigerantes, codigo_interno="REFRI-001", codigo_barras="7892222222222",
            nome="Refrigerante Cola", preco_unitario_centavos=600,
            estoque_atual_unidades=24, estoque_minimo_unidades=24, ativo=False,
        )

    def nomes(self, **params):
        resposta = self.client.get(URL_PRODUTOS, params)
        self.assertEqual(resposta.status_code, 200)
        return [p["nome"] for p in resposta.data["results"]]

    def test_busca_por_nome_marca_e_codigos(self):
        self.assertEqual(self.nomes(busca="pilsen"), ["Cerveja Pilsen"])
        self.assertEqual(self.nomes(busca="lupulada"), ["Cerveja IPA"])
        self.assertEqual(self.nomes(busca="refri-001"), ["Refrigerante Cola"])
        self.assertEqual(self.nomes(busca="7891111"), ["Cerveja Pilsen"])

    def test_filtros(self):
        self.assertEqual(self.nomes(categoria=self.refrigerantes.id), ["Refrigerante Cola"])
        self.assertEqual(self.nomes(ativo="true"), ["Cerveja IPA", "Cerveja Pilsen"])
        self.assertEqual(self.nomes(ativo="false"), ["Refrigerante Cola"])

    def test_abaixo_minimo_inclui_igual_ao_minimo(self):
        self.assertEqual(self.nomes(abaixo_minimo="true"), ["Cerveja IPA", "Refrigerante Cola"])
        self.assertEqual(self.nomes(abaixo_minimo="false"), ["Cerveja Pilsen"])

    def test_ordenacao(self):
        self.assertEqual(
            self.nomes(ordering="-preco_unitario_centavos"),
            ["Cerveja IPA", "Refrigerante Cola", "Cerveja Pilsen"],
        )

    def test_formato_paginado(self):
        resposta = self.client.get(URL_PRODUTOS, {"page_size": 2})
        self.assertEqual(resposta.data["count"], 3)
        self.assertEqual(resposta.data["page_size"], 2)
        self.assertIsNotNone(resposta.data["next"])

    def test_atendente_consulta(self):
        self.autenticar(self.atendente)
        self.assertEqual(self.client.get(URL_PRODUTOS).status_code, 200)
        self.assertEqual(self.client.get(f"{URL_PRODUTOS}{self.pilsen.id}/").status_code, 200)

    def test_codigo_barras_encontra_produto_ativo(self):
        self.autenticar(self.atendente)
        resposta = self.client.get(f"{URL_PRODUTOS}codigo-barras/7891111111111/")
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.data["id"], self.pilsen.id)

    def test_codigo_barras_ignora_inativo_e_inexistente(self):
        for codigo in ("7892222222222", "0000000000000"):
            with self.subTest(codigo=codigo):
                resposta = self.client.get(f"{URL_PRODUTOS}codigo-barras/{codigo}/")
                self.assertEqual(resposta.status_code, 404)
                self.assertEqual(resposta.data["codigo"], "not_found")

    def test_produto_inexistente_retorna_404(self):
        self.assertEqual(self.client.get(f"{URL_PRODUTOS}99999/").status_code, 404)


class RestricoesBancoTests(BaseAPITest):
    """As restrições valem também fora da API (defesa em profundidade)."""

    def test_estoque_negativo_e_barrado_pelo_banco(self):
        produto = self.criar_produto()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Produto.objects.filter(pk=produto.pk).update(estoque_atual_unidades=-1)

    def test_unidades_por_caixa_zero_e_barrado_pelo_banco(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.criar_produto(unidades_por_caixa=0)

    def test_nome_de_categoria_unico_no_banco(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Categoria.objects.create(nome="cervejas")
