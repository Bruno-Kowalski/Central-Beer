"""Popula o banco com dados de demonstração (idempotente: pode rodar várias vezes).

Uso:
    python manage.py seed_demo                    # usuários, categorias, produtos e estoque
    python manage.py seed_demo --com-vendas       # + caixa aberto com vendas, retirada e um cancelamento
    python manage.py seed_demo --senha "Minha-Senha-Demo"

Tudo passa pelos services (mesmas regras da API). Marcas e códigos de barras são fictícios.
"""

import os
import secrets
import uuid

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.caixa import services as caixa_services
from apps.caixa.models import MovimentacaoCaixa
from apps.caixa.selectors import caixa_aberto
from apps.estoque import services as estoque_services
from apps.integracoes import services as integracoes_services
from apps.produtos.models import Categoria, Produto
from apps.usuarios.models import Usuario
from apps.vendas import services as vendas_services
from apps.vendas.models import Venda

USUARIOS = [
    ("admin.demo", "Administrador Demo", Usuario.Perfil.ADMINISTRADOR),
    ("atendente.demo", "Atendente Demo", Usuario.Perfil.ATENDENTE),
]

CATEGORIAS = ["Cervejas", "Refrigerantes", "Águas", "Sucos", "Destilados", "Energéticos"]

# (código interno, código de barras, nome, marca, apresentação, categoria, preço, un/caixa, mínimo, entrada)
PRODUTOS = [
    ("CERV-001", "7890000000017", "Cerveja Pilsen Lata", "Serra Alta", "Lata 350 ml", "Cervejas", 450, 12, 48, 240),
    ("CERV-002", "7890000000024", "Cerveja Pilsen Long Neck", "Serra Alta", "Long neck 355 ml", "Cervejas", 690, 24, 48, 144),
    ("CERV-003", "7890000000031", "Cerveja IPA Garrafa", "Lúpulo Bravo", "Garrafa 600 ml", "Cervejas", 1890, 12, 24, 18),
    ("CERV-004", "7890000000048", "Cerveja Puro Malte Lata", "Vale Dourado", "Lata 473 ml", "Cervejas", 590, 12, 36, 96),
    ("REFRI-001", "7890000000055", "Refrigerante Cola", "Fresca", "Garrafa 2 L", "Refrigerantes", 990, 6, 18, 60),
    ("REFRI-002", "7890000000062", "Refrigerante Guaraná Lata", "Fresca", "Lata 350 ml", "Refrigerantes", 450, 12, 24, 72),
    ("AGUA-001", "7890000000079", "Água Mineral sem Gás", "Fonte Clara", "Garrafa 500 ml", "Águas", 250, 12, 36, 120),
    ("AGUA-002", "7890000000086", "Água Mineral com Gás", "Fonte Clara", "Garrafa 500 ml", "Águas", 300, 12, 24, 12),
    ("SUCO-001", "7890000000093", "Suco de Uva Integral", "Pomar", "Garrafa 1 L", "Sucos", 1490, 6, 12, 30),
    ("DEST-001", "7890000000109", "Cachaça Prata", "Alambique Mineiro", "Garrafa 700 ml", "Destilados", 3490, 6, 6, 12),
    ("DEST-002", "7890000000116", "Vodka Tradicional", "Neve", "Garrafa 1 L", "Destilados", 4290, 6, 6, 4),
    ("ENER-001", "7890000000123", "Energético Lata", "Turbo", "Lata 250 ml", "Energéticos", 890, 24, 24, 48),
]

# NCM (tabela TIPI) por categoria, necessário para emitir NFC-e.
NCM_POR_CODIGO = {
    "CERV-001": "22030000", "CERV-002": "22030000", "CERV-003": "22030000", "CERV-004": "22030000",
    "REFRI-001": "22021000", "REFRI-002": "22021000",
    "AGUA-001": "22011000", "AGUA-002": "22011000",
    "SUCO-001": "20096900",
    "DEST-001": "22084000", "DEST-002": "22086000",
    "ENER-001": "22029900",
}


class Command(BaseCommand):
    help = "Popula o banco com dados de demonstração (idempotente)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--senha",
            help="Senha dos usuários de demonstração criados agora (padrão: variável DEMO_SENHA ou senha aleatória).",
        )
        parser.add_argument(
            "--com-vendas", action="store_true",
            help="Também abre um caixa e registra vendas de exemplo (só se ainda não houver vendas).",
        )

    def handle(self, *args, **opcoes):
        senha = opcoes["senha"] or os.getenv("DEMO_SENHA") or ""
        senha_gerada = not senha
        if senha_gerada:
            senha = secrets.token_urlsafe(12)

        with transaction.atomic():
            usuarios, criados = self._usuarios(senha)
            categorias = self._categorias()
            produtos = self._produtos(categorias, usuarios["admin.demo"])

        if criados:
            self.stdout.write(self.style.SUCCESS(f"Usuários criados: {', '.join(criados)}"))
            if senha_gerada:
                self.stdout.write(self.style.WARNING(f"Senha gerada para eles (anote, não será exibida de novo): {senha}"))
        else:
            self.stdout.write("Usuários de demonstração já existiam (senhas mantidas).")

        if opcoes["com_vendas"]:
            self._vendas(usuarios, produtos)

        self.stdout.write(self.style.SUCCESS("Dados de demonstração prontos."))

    # -----------------------------------------------------------------------

    def _usuarios(self, senha):
        usuarios, criados = {}, []
        for username, nome, perfil in USUARIOS:
            usuario = Usuario.objects.filter(username=username).first()
            if usuario is None:
                usuario = Usuario.objects.create_user(username, nome, senha, perfil=perfil)
                criados.append(username)
            usuarios[username] = usuario
        return usuarios, criados

    def _categorias(self):
        categorias = {}
        for nome in CATEGORIAS:
            categoria = Categoria.objects.filter(nome__iexact=nome).first() or Categoria.objects.create(nome=nome)
            categorias[nome] = categoria
        return categorias

    def _produtos(self, categorias, admin):
        produtos, novos = {}, 0
        for (codigo, barras, nome, marca, apresentacao, categoria, preco,
             por_caixa, minimo, entrada) in PRODUTOS:
            produto, criado = Produto.objects.get_or_create(
                codigo_interno=codigo,
                defaults={
                    "codigo_barras": barras, "nome": nome, "marca": marca, "apresentacao": apresentacao,
                    "categoria": categorias[categoria], "preco_unitario_centavos": preco,
                    "ncm": NCM_POR_CODIGO.get(codigo, ""),
                    "unidades_por_caixa": por_caixa, "estoque_minimo_unidades": minimo,
                },
            )
            if criado:
                novos += 1
                # Estoque inicial sempre por movimentação (nunca direto no saldo).
                estoque_services.registrar_entrada(
                    produto_id=produto.id, usuario=admin, quantidade=entrada, motivo="Estoque inicial (demonstração)"
                )
            elif not produto.ncm and NCM_POR_CODIGO.get(codigo):
                # Bancos criados antes do campo NCM: completa sem sobrescrever o que o admin já informou.
                Produto.objects.filter(pk=produto.pk, ncm="").update(ncm=NCM_POR_CODIGO[codigo])
            produtos[codigo] = produto
        self.stdout.write(f"Categorias: {len(categorias)} | produtos novos: {novos} de {len(PRODUTOS)}")
        return produtos

    def _vendas(self, usuarios, produtos):
        if Venda.objects.exists():
            self.stdout.write("Já existem vendas: nenhuma venda de exemplo foi criada.")
            return

        admin, atendente = usuarios["admin.demo"], usuarios["atendente.demo"]
        caixa = caixa_aberto() or caixa_services.abrir_caixa(usuario=atendente, valor_inicial_centavos=20000)

        def vender(itens, pagamentos):
            venda, _ = vendas_services.finalizar_venda(
                usuario=atendente, operacao_uid=str(uuid.uuid4()), itens=itens, pagamentos=pagamentos
            )
            # Mesmo fluxo do PDV: a NFC-e é enviada logo após a venda (falha a deixa pendente).
            integracoes_services.transmitir_automaticamente(venda, usuario=atendente)
            return venda

        def item(codigo, quantidade, modo="UNIDADE"):
            return {"produto_id": produtos[codigo].id, "modo_venda": modo, "quantidade": quantidade}

        # 1 caixa de lata (12 × 4,50 = 54,00) no PIX
        vender([item("CERV-001", 1, "CAIXA")], [{"forma": "PIX", "valor_aplicado_centavos": 5400}])
        # 6 long necks (41,40) + 2 águas (5,00) = 46,40 em dinheiro, cliente entrega 50,00
        vender([item("CERV-002", 6), item("AGUA-001", 2)],
               [{"forma": "DINHEIRO", "valor_aplicado_centavos": 4640, "valor_recebido_centavos": 5000}])
        # Cachaça + refrigerante (34,90 + 9,90 = 44,80) dividido em dois cartões de crédito
        vender([item("DEST-001", 1), item("REFRI-001", 1)],
               [{"forma": "CREDITO", "valor_aplicado_centavos": 3000},
                {"forma": "CREDITO", "valor_aplicado_centavos": 1480}])
        # 4 energéticos (35,60) no débito
        vender([item("ENER-001", 4)], [{"forma": "DEBITO", "valor_aplicado_centavos": 3560}])
        # 2 IPAs (37,80): PIX + dinheiro com troco
        vender([item("CERV-003", 2)],
               [{"forma": "PIX", "valor_aplicado_centavos": 2000},
                {"forma": "DINHEIRO", "valor_aplicado_centavos": 1780, "valor_recebido_centavos": 2000}])
        # Venda cancelada pelo administrador (estorna o estoque)
        cancelada = vender([item("SUCO-001", 2)], [{"forma": "PIX", "valor_aplicado_centavos": 2980}])
        vendas_services.cancelar_venda(venda_id=cancelada.id, usuario=admin, motivo="Cliente desistiu (demonstração)")

        if not MovimentacaoCaixa.objects.filter(caixa=caixa).exists():
            caixa_services.registrar_movimentacao(
                caixa_id=caixa.id, usuario=atendente, tipo=MovimentacaoCaixa.Tipo.RETIRADA,
                valor_centavos=5000, motivo="Sangria para o cofre (demonstração)",
            )
        self.stdout.write(f"Caixa #{caixa.id} aberto com 6 vendas de exemplo (1 cancelada) e uma retirada.")
