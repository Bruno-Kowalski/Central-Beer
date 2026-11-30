from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerSplitView

from apps.core.views import health

admin.site.site_header = "CentralBeer — Administração"
admin.site.site_title = "CentralBeer"
admin.site.index_title = "Gestão"

# Rotas da API v1: cada app de domínio inclui as suas aqui.
api_v1 = [
    path("auth/", include("apps.usuarios.urls_auth")),
    path("", include("apps.produtos.urls")),
    path("", include("apps.estoque.urls")),
    path("", include("apps.caixa.urls")),
    path("", include("apps.vendas.urls")),
    path("", include("apps.relatorios.urls")),
    path("", include("apps.usuarios.urls")),
    path("", include("apps.integracoes.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path("api/v1/", include(api_v1)),
    # Documentação OpenAPI
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    # "Split": o script de inicialização vem de /api/docs/?script= em vez de inline (CSP sem 'unsafe-inline').
    path("api/docs/", SpectacularSwaggerSplitView.as_view(url_name="schema"), name="swagger-ui"),
    path("api/redoc/", SpectacularRedocView.as_view(url_name="schema"), name="redoc"),
]
