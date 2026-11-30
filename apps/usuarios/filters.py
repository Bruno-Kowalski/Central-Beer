import django_filters
from django.db.models import Q

from .models import Usuario


class UsuarioFilter(django_filters.FilterSet):
    busca = django_filters.CharFilter(method="filtrar_busca", label="Busca por nome ou nome de acesso")
    perfil = django_filters.ChoiceFilter(choices=Usuario.Perfil.choices)

    class Meta:
        model = Usuario
        fields = ["perfil", "ativo"]

    def filtrar_busca(self, queryset, name, valor):
        valor = valor.strip()
        return queryset.filter(Q(nome__icontains=valor) | Q(username__icontains=valor)) if valor else queryset
