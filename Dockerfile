# Backend do CentralBeer (Django + Gunicorn). Usado no Render (plano gratuito),
# no docker-compose local e no CI. O front é publicado à parte (Render Static Site).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dependências primeiro: a camada fica em cache enquanto o requirements.txt não mudar.
# psycopg[binary] já traz a libpq, então não é preciso compilador nem libpq-dev.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Estáticos (admin, Swagger) entram na imagem: o plano gratuito não tem disco nem
# pre-deploy. A chave abaixo existe só neste comando (>= 32 bytes por causa do JWT);
# não fica como variável de ambiente da imagem. collectstatic não acessa o banco.
RUN DJANGO_SECRET_KEY=chave-somente-para-o-build-do-docker-00000 DJANGO_DEBUG=False \
    python manage.py collectstatic --noinput \
    && chmod +x entrypoint.sh \
    && useradd --create-home --uid 10001 app

USER app

EXPOSE 8000

ENTRYPOINT ["./entrypoint.sh"]
