"""
Configurações do CentralBeer.

Todos os valores sensíveis ou que variam por ambiente vêm de variáveis de
ambiente (arquivo .env em desenvolvimento, painel do Render em produção).
Veja .env.example e a seção 13 do CLAUDE.md.
"""

import os
from datetime import timedelta
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")


def env_bool(nome, padrao=False):
    valor = os.getenv(nome)
    if valor is None or valor.strip() == "":
        return padrao
    return valor.strip().lower() in {"1", "true", "t", "yes", "y", "sim", "on"}


def env_int(nome, padrao):
    valor = os.getenv(nome)
    if valor is None or valor.strip() == "":
        return padrao
    return int(valor)


def env_lista(nome, padrao=""):
    valor = os.getenv(nome, padrao)
    return [item.strip() for item in valor.split(",") if item.strip()]


# ---------------------------------------------------------------------------
# Núcleo
# ---------------------------------------------------------------------------

DEBUG = env_bool("DJANGO_DEBUG", False)

SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY não definida. Ela é obrigatória com DJANGO_DEBUG=False."
        )
    # Falso positivo do bandit: só com DEBUG=True.
    SECRET_KEY = "django-insecure-somente-desenvolvimento-local"  # nosec B105

ALLOWED_HOSTS = env_lista(
    "DJANGO_ALLOWED_HOSTS",
    "localhost,127.0.0.1" if DEBUG else "",
)

# O Render injeta o hostname público do serviço.
RENDER_EXTERNAL_HOSTNAME = os.getenv("RENDER_EXTERNAL_HOSTNAME")
if RENDER_EXTERNAL_HOSTNAME and RENDER_EXTERNAL_HOSTNAME not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(RENDER_EXTERNAL_HOSTNAME)

CSRF_TRUSTED_ORIGINS = env_lista("DJANGO_CSRF_TRUSTED_ORIGINS")

# ---------------------------------------------------------------------------
# Aplicações
# ---------------------------------------------------------------------------

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Terceiros
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",
    "drf_spectacular",
    "django_filters",
    # Projeto
    "apps.core.apps.CoreConfig",
    "apps.usuarios.apps.UsuariosConfig",
    "apps.produtos.apps.ProdutosConfig",
    "apps.estoque.apps.EstoqueConfig",
    "apps.caixa.apps.CaixaConfig",
    "apps.vendas.apps.VendasConfig",
    "apps.relatorios.apps.RelatoriosConfig",
    "apps.integracoes.apps.IntegracoesConfig",
]

AUTH_USER_MODEL = "usuarios.Usuario"

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.middleware.CabecalhosSegurancaMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ---------------------------------------------------------------------------
# Banco de dados
# SQLite no desenvolvimento; PostgreSQL (Neon) em produção via DATABASE_URL.
# A URL do Neon já traz ?sslmode=require.
# ---------------------------------------------------------------------------

DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{BASE_DIR / 'db.sqlite3'}"

DATABASES = {
    "default": dj_database_url.parse(
        DATABASE_URL,
        conn_max_age=env_int("DB_CONN_MAX_AGE", 60),
        conn_health_checks=True,
    )
}

# Endpoint pooled do Neon (PgBouncer em modo transação) não suporta
# cursores server-side nem conexões persistentes.
if "-pooler" in DATABASE_URL:
    DATABASES["default"]["DISABLE_SERVER_SIDE_CURSORS"] = True
    DATABASES["default"]["CONN_MAX_AGE"] = 0

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ---------------------------------------------------------------------------
# Senhas
# ---------------------------------------------------------------------------

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ---------------------------------------------------------------------------
# Internacionalização
# ---------------------------------------------------------------------------

LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

# ---------------------------------------------------------------------------
# Arquivos estáticos (WhiteNoise)
# ---------------------------------------------------------------------------

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]

STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        ),
    },
}

# ---------------------------------------------------------------------------
# CORS (frontend React)
# ---------------------------------------------------------------------------

CORS_ALLOWED_ORIGINS = env_lista("DJANGO_CORS_ALLOWED_ORIGINS")
# O front lê o nome do arquivo dos relatórios CSV (o download é feito via axios).
CORS_EXPOSE_HEADERS = ["Content-Disposition"]

# ---------------------------------------------------------------------------
# Django REST Framework
# ---------------------------------------------------------------------------

REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.PaginacaoPadrao",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.UserRateThrottle",
        "rest_framework.throttling.AnonRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "user": "1000/hour",
        "anon": "30/minute",
        "login": "10/minute",
    },
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.core.exceptions.tratador_excecoes",
    "DATETIME_FORMAT": "iso-8601",
}

# ---------------------------------------------------------------------------
# JWT (djangorestframework-simplejwt)
# ---------------------------------------------------------------------------

JWT_SIGNING_KEY = os.getenv("JWT_SIGNING_KEY") or SECRET_KEY

# HS256 exige chave de pelo menos 32 bytes (RFC 7518, seção 3.2).
if not DEBUG and len(JWT_SIGNING_KEY.encode()) < 32:
    raise ImproperlyConfigured(
        "A chave de assinatura JWT (JWT_SIGNING_KEY ou DJANGO_SECRET_KEY) precisa ter "
        "pelo menos 32 bytes em produção."
    )

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env_int("JWT_ACCESS_MINUTES", 30)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env_int("JWT_REFRESH_DAYS", 1)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": True,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "SIGNING_KEY": JWT_SIGNING_KEY,
    "ALGORITHM": "HS256",
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# ---------------------------------------------------------------------------
# OpenAPI / Swagger (drf-spectacular)
# ---------------------------------------------------------------------------

# Swagger UI e ReDoc vêm da CDN em versões FIXAS (nunca "@latest"): versões publicadas no
# npm são imutáveis, e a CSP das páginas libera só estes caminhos exatos.
SWAGGER_UI_VERSAO = "5.36.0"
REDOC_VERSAO = "2.5.4"  # a 3.x exige <script type="module">, que o template do drf-spectacular não usa
CDN_SWAGGER_UI = f"https://cdn.jsdelivr.net/npm/swagger-ui-dist@{SWAGGER_UI_VERSAO}"
CDN_REDOC = f"https://cdn.jsdelivr.net/npm/redoc@{REDOC_VERSAO}"

SPECTACULAR_SETTINGS = {
    "TITLE": "CentralBeer API",
    "DESCRIPTION": (
        "API REST do CentralBeer — gestão de produtos, estoque, vendas e caixa de uma "
        "distribuidora de bebidas.\n\n"
        "**Autenticação:** faça `POST /api/v1/auth/login/`, copie o `access` e use o botão "
        "**Authorize** (o prefixo `Bearer` é adicionado automaticamente).\n\n"
        "**Convenções:** valores monetários em centavos inteiros (campos `_centavos`), "
        "datas em ISO 8601 com fuso, listas paginadas com 20 itens por página e erros no "
        "formato `{detail, codigo, erros}`."
    ),
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "SWAGGER_UI_DIST": CDN_SWAGGER_UI,
    "SWAGGER_UI_FAVICON_HREF": f"{CDN_SWAGGER_UI}/favicon-32x32.png",
    "REDOC_DIST": CDN_REDOC,
    "SWAGGER_UI_SETTINGS": {
        "persistAuthorization": True,
        "displayRequestDuration": True,
        "validatorUrl": None,  # sem chamada ao validador externo do swagger.io
    },
    # Nomes estáveis para enums com o mesmo nome de campo em serializers diferentes.
    "ENUM_NAME_OVERRIDES": {
        "TipoMovimentacaoEstoqueEnum": "apps.estoque.models.MovimentacaoEstoque.Tipo",
        "TipoAjusteEstoqueEnum": "apps.estoque.serializers.TIPOS_AJUSTE_CHOICES",
        "ModoQuantidadeEnum": "apps.core.choices.ModoQuantidade",
        "PerfilEnum": "apps.usuarios.models.Usuario.Perfil",
        "FormaPagamentoEnum": "apps.core.choices.FormaPagamento",
        "StatusCaixaEnum": "apps.caixa.models.Caixa.Status",
        "TipoMovimentacaoCaixaEnum": "apps.caixa.models.MovimentacaoCaixa.Tipo",
        "StatusVendaEnum": "apps.vendas.models.Venda.Status",
        "TipoDescontoEnum": "apps.vendas.serializers.TIPOS_DESCONTO",
        "StatusNotaFiscalEnum": "apps.integracoes.models.NotaFiscal.Status",
        "AmbienteNotaFiscalEnum": "apps.integracoes.models.NotaFiscal.Ambiente",
    },
    "TAGS": [
        {"name": "Autenticação", "description": "Login, renovação e revogação de tokens JWT."},
        {"name": "Usuários"},
        {"name": "Categorias"},
        {"name": "Produtos"},
        {"name": "Estoque"},
        {"name": "Caixa"},
        {"name": "Vendas"},
        {"name": "Relatórios"},
        {"name": "Notas fiscais", "description": "Emissão de NFC-e pela Focus NFe (ou em modo simulado)."},
    ],
}

# ---------------------------------------------------------------------------
# Segurança (produção)
# ---------------------------------------------------------------------------

# O Render termina o TLS no proxy e repassa X-Forwarded-Proto.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", False)
SECURE_REDIRECT_EXEMPT = [r"^health/$"]
SESSION_COOKIE_SECURE = env_bool("DJANGO_SESSION_COOKIE_SECURE", False)
CSRF_COOKIE_SECURE = env_bool("DJANGO_CSRF_COOKIE_SECURE", False)
SECURE_HSTS_SECONDS = env_int("DJANGO_SECURE_HSTS_SECONDS", 0)
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
SECURE_HSTS_PRELOAD = SECURE_HSTS_SECONDS > 0
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
# A API usa JWT: nenhum JavaScript precisa ler o cookie CSRF (usado só pelo Django Admin).
CSRF_COOKIE_HTTPONLY = True

# Cabeçalhos enviados por apps.core.middleware.CabecalhosSegurancaMiddleware.
CSP_API = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"
CSP_PAGINAS = "; ".join([
    "default-src 'self'",
    f"script-src 'self' {CDN_SWAGGER_UI}/ {CDN_REDOC}/",
    # Os templates do Swagger/ReDoc e do Django Admin têm blocos <style> próprios.
    f"style-src 'self' 'unsafe-inline' {CDN_SWAGGER_UI}/ https://fonts.googleapis.com",
    "font-src 'self' data: https://fonts.gstatic.com",
    f"img-src 'self' data: {CDN_SWAGGER_UI}/",
    "worker-src 'self' blob:",  # o ReDoc processa o schema num Web Worker
    "connect-src 'self'",
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "object-src 'none'",
])
PERMISSIONS_POLICY = (
    "accelerometer=(), camera=(), geolocation=(), gyroscope=(), magnetometer=(), "
    "microphone=(), payment=(), usb=()"
)

# ---------------------------------------------------------------------------
# Integração fiscal: Focus NFe (NFC-e)
# ---------------------------------------------------------------------------
# "simulado" (padrão) imita as respostas da API sem chamar a Focus e sem valor fiscal.
# "homologacao"/"producao" exigem FOCUS_NFE_TOKEN e FOCUS_NFE_CNPJ_EMITENTE (nunca no repositório).

FOCUS_NFE_MODOS = ("simulado", "homologacao", "producao")
FOCUS_NFE_MODO = os.getenv("FOCUS_NFE_MODO", "simulado").strip().lower()
if FOCUS_NFE_MODO not in FOCUS_NFE_MODOS:
    raise ImproperlyConfigured(f"FOCUS_NFE_MODO deve ser um de: {', '.join(FOCUS_NFE_MODOS)}.")
FOCUS_NFE_TOKEN = os.getenv("FOCUS_NFE_TOKEN", "").strip()
FOCUS_NFE_CNPJ_EMITENTE = "".join(c for c in os.getenv("FOCUS_NFE_CNPJ_EMITENTE", "") if c.isdigit())
FOCUS_NFE_TIMEOUT_CONEXAO = env_int("FOCUS_NFE_TIMEOUT_CONEXAO", 3)
FOCUS_NFE_TIMEOUT_LEITURA = env_int("FOCUS_NFE_TIMEOUT_LEITURA", 20)
# Tributação padrão dos itens (Simples Nacional, revenda dentro do estado). Ajuste com o contador.
FOCUS_NFE_CFOP = os.getenv("FOCUS_NFE_CFOP", "5102")
FOCUS_NFE_ICMS_SITUACAO_TRIBUTARIA = os.getenv("FOCUS_NFE_ICMS_SITUACAO_TRIBUTARIA", "102")
FOCUS_NFE_ICMS_ORIGEM = os.getenv("FOCUS_NFE_ICMS_ORIGEM", "0")

# ---------------------------------------------------------------------------
# Logs no stdout (capturados pelo Render)
# ---------------------------------------------------------------------------

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "simples": {"format": "{asctime} {levelname} {name}: {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "simples"},
    },
    "root": {"handlers": ["console"], "level": os.getenv("DJANGO_LOG_LEVEL", "INFO")},
}
