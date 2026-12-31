from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import (
	CategoryViewSet,
	ProductBulkDeleteView,
	ProductDeleteConfirmView,
	ProductDeleteRequestView,
	ProductDeleteResendView,
	ProductImageUploadView,
	ProductViewSet,
)

app_name = "products"

router = DefaultRouter()
router.register("categories", CategoryViewSet, basename="categories")
router.register("items", ProductViewSet, basename="products")

urlpatterns = [
	path(
		"items/delete/request/",
		ProductDeleteRequestView.as_view(),
		name="products-delete-request",
	),
	path(
		"items/delete/confirm/",
		ProductDeleteConfirmView.as_view(),
		name="products-delete-confirm",
	),
	path(
		"items/delete/resend/",
		ProductDeleteResendView.as_view(),
		name="products-delete-resend",
	),
	path(
		"items/bulk-delete/",
		ProductBulkDeleteView.as_view(),
		name="products-bulk-delete",
	),
	path(
		"items/<slug:slug>/images/",
		ProductImageUploadView.as_view(),
		name="product-images",
	),
	path(
		"items/<slug:slug>/images/<int:image_id>/",
		ProductImageUploadView.as_view(),
		name="product-image-detail",
	),
	path("", include(router.urls)),
]
