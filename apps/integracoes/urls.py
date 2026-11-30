from rest_framework.routers import SimpleRouter

from .views import NotaFiscalViewSet

router = SimpleRouter()
router.register("notas-fiscais", NotaFiscalViewSet, basename="notas-fiscais")

urlpatterns = router.urls
