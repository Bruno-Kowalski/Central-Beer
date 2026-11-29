from rest_framework.routers import SimpleRouter

from .views import CategoriaViewSet, ProdutoViewSet

router = SimpleRouter()
router.register("categorias", CategoriaViewSet, basename="categoria")
router.register("produtos", ProdutoViewSet, basename="produto")

urlpatterns = router.urls
