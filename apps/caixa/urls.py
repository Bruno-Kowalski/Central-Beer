from rest_framework.routers import SimpleRouter

from .views import CaixaViewSet

router = SimpleRouter()
router.register("caixas", CaixaViewSet, basename="caixa")

urlpatterns = router.urls
