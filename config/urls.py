from django.contrib import admin
from django.urls import include, path

from apps.core.views import health

admin.site.site_header = "CentralBeer — Administração"
admin.site.site_title = "CentralBeer"
admin.site.index_title = "Gestão"

# Rotas da API v1: cada app de domínio inclui as suas aqui.
api_v1 = []

urlpatterns = [
    path("admin/", admin.site.urls),
    path("health/", health, name="health"),
    path("api/v1/", include(api_v1)),
]
