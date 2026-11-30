#!/bin/sh
# Roda a cada início do container (inclusive em cada cold start do Render gratuito),
# então todos os passos são idempotentes e rápidos quando não há nada a fazer.
set -e

# O banco pode ainda estar subindo (Postgres do compose) ou acordando (Neon gratuito
# suspende o compute ocioso): tenta o migrate algumas vezes antes de desistir.
tentativa=1
until python manage.py migrate --noinput; do
    if [ "$tentativa" -ge 5 ]; then
        echo "Banco de dados indisponível após $tentativa tentativas." >&2
        exit 1
    fi
    echo "Banco de dados indisponível; nova tentativa em 5 s ($tentativa/5)." >&2
    tentativa=$((tentativa + 1))
    sleep 5
done

python manage.py flushexpiredtokens
python manage.py garantir_admin

# Dados de demonstração opcionais (apresentação). Exige DEMO_SENHA, para a senha
# nunca ser gerada e impressa nos logs.
if [ "${DJANGO_SEED_DEMO:-False}" = "True" ]; then
    if [ -z "${DEMO_SENHA:-}" ]; then
        echo "DJANGO_SEED_DEMO=True exige DEMO_SENHA." >&2
        exit 1
    fi
    python manage.py seed_demo --com-vendas
fi

# O Render injeta PORT (padrão 10000); localmente, 8000.
exec gunicorn config.wsgi:application \
    --bind "0.0.0.0:${PORT:-8000}" \
    --workers "${WEB_CONCURRENCY:-2}" \
    --timeout 120 \
    --access-logfile -
