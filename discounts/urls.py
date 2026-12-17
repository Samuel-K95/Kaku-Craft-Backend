from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import DiscountViewSet

app_name = "discounts"

router = DefaultRouter()
router.register(r"items", DiscountViewSet, basename="discount")

urlpatterns = [
    path("", include(router.urls)),
]
