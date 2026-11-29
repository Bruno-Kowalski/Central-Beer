# Pagamentos: a venda aceita vários pagamentos, inclusive repetindo a forma
# (ex.: dois cartões de crédito, PIX de duas pessoas), até a soma igualar o
# total. Decisão do usuário: substitui o "até 2/até 3 formas, sem repetir" da
# documentação da Fase 1. O limite abaixo é só proteção contra entrada abusiva.
MAX_PAGAMENTOS_POR_VENDA = 50

# Limites de sanidade da entrada da API.
MAX_ITENS_POR_VENDA = 100
MAX_QUANTIDADE_POR_ITEM = 10_000
