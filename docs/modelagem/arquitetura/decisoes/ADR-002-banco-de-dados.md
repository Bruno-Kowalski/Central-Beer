# ADR-002 — SQLite no desenvolvimento e PostgreSQL (Neon) em produção

- **Situação:** aceita
- **Data:** 29/11/2026
- **Em relação à Fase 1:** substitui "usar SQLite na primeira versão" (Documento de Arquitetura, seção 11.1)

## Contexto

A Fase 1 escolheu o SQLite pelo escopo pequeno (uma loja, um caixa) e por dispensar um servidor de banco. Na implementação, surgiram dois problemas:

1. **Hospedagem:** o plano gratuito do Render não tem disco persistente. Um arquivo SQLite seria apagado a cada deploy, reinício ou hibernação do serviço ([ADR-007](ADR-007-hospedagem-render-neon.md)).
2. **Concorrência:** a finalização da venda bloqueia produtos e caixa com `SELECT ... FOR UPDATE` para impedir, por exemplo, que dois atendentes vendam a última unidade ao mesmo tempo. O SQLite não oferece esse bloqueio por linha.

## Decisão

- **Produção:** PostgreSQL 18 no plano gratuito do Neon (AWS us-east-1), informado por `DATABASE_URL` com SSL (`sslmode=require`). Usa-se a conexão direta, sem o *pooler*, que é suficiente para o volume do projeto.
- **Desenvolvimento:** SQLite continua como padrão (`DATABASE_URL=sqlite:///db.sqlite3`), para que o projeto rode sem instalar nada além do Python. O `docker-compose.yml` oferece um PostgreSQL local para quem quiser reproduzir a produção.
- O banco é configurado com `dj-database-url`, com `CONN_MAX_AGE` baixo e `conn_health_checks`, porque o Neon suspende o compute ocioso.
- As regras críticas também são garantidas no banco (`CheckConstraint` e `UniqueConstraint`), não só no código.

## Consequências

- O código não usa recursos exclusivos de um dos bancos; a mesma suíte roda nos dois.
- Os testes de concorrência real (última unidade, *lost update*, `operacao_uid` simultâneo, dois caixas abertos) só rodam no PostgreSQL. No SQLite eles são pulados; **o CI roda a suíte inteira em PostgreSQL 18**, a mesma versão da produção.
- O primeiro acesso depois de um período sem uso é mais lento (o compute do Neon acorda). O `entrypoint.sh` tenta o `migrate` algumas vezes antes de desistir.

## Alternativas consideradas

- **SQLite em produção:** inviável sem disco persistente e sem bloqueio por linha.
- **Banco gerenciado do Render:** o plano gratuito expira após um período; o Neon gratuito não expira.
