from decimal import Decimal, InvalidOperation

from django.db.models import Max, Min, Q
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from common.pagination import OptionalPageNumberPagination
from common.validators import validate_image_upload

from .delete_challenge import (
	confirm_delete_challenge,
	issue_delete_challenge,
	mask_email,
	resend_delete_challenge,
)
from .models import (
	CLOTHING_CATEGORY_SLUGS,
	Category,
	Product,
	ProductDeleteChallenge,
	ProductImage,
	ProductSizeVariant,
)
from .permissions import ADMIN_ROLES, IsAdminOrSuperAdmin
from .serializers import (
	CategorySerializer,
	ProductBulkDeleteSerializer,
	ProductDeleteConfirmSerializer,
	ProductDeleteResendSerializer,
	ProductImageSerializer,
	ProductImageWriteSerializer,
	ProductSerializer,
	ProductWriteSerializer,
)

DELETE_VERIFICATION_REQUIRED = "Request a verification code before deleting products."


class CategoryViewSet(viewsets.ModelViewSet):
	queryset = Category.objects.all()
	serializer_class = CategorySerializer
	lookup_field = "slug"

	def get_permissions(self):
		if self.action in ["list", "retrieve"]:
			return [AllowAny()]
		return [IsAdminOrSuperAdmin()]

	def get_queryset(self):
		queryset = Category.objects.all()
		user = self.request.user
		is_admin = (
			getattr(user, "is_authenticated", False)
			and getattr(user, "role", None) in ADMIN_ROLES
		)
		if self.action in ["list", "retrieve"] and not is_admin:
			queryset = queryset.filter(is_active=True)
		return queryset


# Search words that should also match products by swatch.
COLOR_NAME_MAP = {
	"terracotta": ["#B85D43"],
	"rust": ["#B85D43"],
	"brick": ["#B85D43"],
	"red": ["#B85D43"],
	"sage": ["#52796F", "#A3B19B", "#CCD5AE"],
	"green": ["#52796F", "#A3B19B", "#CCD5AE"],
	"olive": ["#52796F", "#2C302E"],
	"moss": ["#A3B19B"],
	"ochre": ["#D4A373", "#C2B8A3"],
	"camel": ["#D4A373"],
	"tan": ["#D4A373"],
	"gold": ["#D4A373"],
	"sand": ["#C2B8A3", "#D4A373"],
	"beige": ["#C2B8A3", "#D4A373"],
	"oatmeal": ["#C2B8A3", "#EFEBE4"],
	"cream": ["#FDFBF7", "#EFEBE4"],
	"white": ["#FDFBF7", "#EFEBE4"],
	"ivory": ["#FDFBF7", "#EFEBE4"],
	"charcoal": ["#2C302E"],
	"black": ["#2C302E"],
	"dark": ["#2C302E"],
	"blush": ["#E78EA9"],
	"pink": ["#E78EA9"],
	"rose": ["#E78EA9"],
}


def _ids_with_any_color(queryset, hexes):
	# JSON containment lookups aren't available on SQLite; the catalog is small,
	# so match colors in Python against just (id, colors).
	wanted = {h.strip().upper() for h in hexes if h}
	return [
		pk
		for pk, colors in queryset.order_by().values_list("id", "colors")
		if any(isinstance(c, str) and c.upper() in wanted for c in (colors or []))
	]


class ProductViewSet(viewsets.ModelViewSet):
	queryset = Product.objects.select_related("category").prefetch_related(
		"images", "size_variants"
	)
	lookup_field = "slug"
	pagination_class = OptionalPageNumberPagination

	def get_object(self):
		"""Allow retrieve/update by slug or numeric primary key."""
		queryset = self.filter_queryset(self.get_queryset())
		lookup = self.kwargs.get(self.lookup_url_kwarg or self.lookup_field)
		if lookup is not None and str(lookup).isdigit():
			obj = queryset.filter(pk=int(lookup)).first()
			if obj is not None:
				self.check_object_permissions(self.request, obj)
				return obj
		return super().get_object()

	def get_permissions(self):
		if self.action in ["list", "retrieve"]:
			return [AllowAny()]
		return [IsAdminOrSuperAdmin()]

	def get_serializer_class(self):
		if self.action in ["create", "update", "partial_update"]:
			return ProductWriteSerializer
		return ProductSerializer

	def get_queryset(self):
		return self._apply_refinements(self._base_queryset())

	def list(self, request, *args, **kwargs):
		base = self._base_queryset()
		queryset = self._apply_refinements(base)
		page = self.paginate_queryset(queryset)
		if page is None:
			return Response(self.get_serializer(queryset, many=True).data)
		response = self.get_paginated_response(self.get_serializer(page, many=True).data)
		# Facets describe the category/search scope (before price, size, color and
		# availability), so the shop's price slider and swatches stay stable while refining.
		response.data["facets"] = self._facets(base)
		return response

	def _facets(self, base):
		bounds = base.aggregate(price_min=Min("price"), price_max=Max("price"))
		colors = set()
		for value in base.values_list("colors", flat=True):
			colors.update(c for c in (value or []) if isinstance(c, str))
		return {
			"price_min": bounds["price_min"],
			"price_max": bounds["price_max"],
			"colors": sorted(colors),
		}

	def _base_queryset(self):
		"""Visibility + category + search: the scope the shop is browsing."""
		queryset = Product.objects.select_related("category").prefetch_related(
			"images", "size_variants"
		)

		user = self.request.user
		is_admin = (
			getattr(user, "is_authenticated", False)
			and getattr(user, "role", None) in ADMIN_ROLES
		)
		if self.action in ["list", "retrieve"] and not is_admin:
			# Include out_of_stock so pre-order items remain shoppable.
			queryset = queryset.filter(
				is_active=True,
				status__in=[
					Product.ProductStatus.ACTIVE,
					Product.ProductStatus.OUT_OF_STOCK,
				],
			)

		category = self.request.query_params.get("category")
		if category:
			if category.isdigit():
				queryset = queryset.filter(category_id=int(category))
			else:
				queryset = queryset.filter(category__slug=category)

		search = self.request.query_params.get("search")
		if search:
			search_term = search.strip()
			match = (
				Q(name__icontains=search_term)
				| Q(slug__icontains=search_term)
				| Q(description__icontains=search_term)
				| Q(category__name__icontains=search_term)
				| Q(category__slug__icontains=search_term)
				| Q(size__icontains=search_term)
			)
			hexes = COLOR_NAME_MAP.get(search_term.lower())
			if hexes:
				match |= Q(id__in=_ids_with_any_color(queryset, hexes))
			queryset = queryset.filter(match).distinct()

		return queryset

	def _apply_refinements(self, queryset):
		params = self.request.query_params

		min_price = params.get("min_price")
		if min_price:
			try:
				queryset = queryset.filter(price__gte=Decimal(min_price))
			except InvalidOperation as exc:
				raise ValidationError({"min_price": "Must be a valid decimal number."}) from exc

		max_price = params.get("max_price")
		if max_price:
			try:
				queryset = queryset.filter(price__lte=Decimal(max_price))
			except InvalidOperation as exc:
				raise ValidationError({"max_price": "Must be a valid decimal number."}) from exc

		availability = params.get("availability")
		if availability == "in_stock":
			queryset = queryset.filter(stock_quantity__gt=0)
		elif availability == "pre_order":
			queryset = queryset.filter(stock_quantity__lte=0)

		size = params.get("size")
		if size:
			if size not in ProductSizeVariant.Size.values:
				raise ValidationError({"size": "Unknown size."})
			# Sizes only narrow clothing; bags, dolls, etc. stay visible.
			queryset = queryset.filter(
				~Q(category__slug__in=CLOTHING_CATEGORY_SLUGS)
				| Q(size_variants__size=size, size_variants__stock_quantity__gt=0)
				| Q(size_variants__isnull=True, size__icontains=size)
			).distinct()

		color = params.get("color")
		if color:
			queryset = queryset.filter(id__in=_ids_with_any_color(queryset, [color]))

		ids = params.get("ids")
		if ids:
			try:
				id_list = [int(v) for v in ids.split(",") if v.strip()]
			except ValueError as exc:
				raise ValidationError({"ids": "Must be a comma-separated list of integers."}) from exc
			queryset = queryset.filter(id__in=id_list)

		if params.get("on_sale", "").lower() in {"1", "true", "yes"}:
			from discounts.services import build_discount_index

			sale_filter = build_discount_index().discounted_product_filter()
			queryset = queryset.filter(sale_filter) if sale_filter is not None else queryset.none()

		# Admin catalog: optional active/inactive filter (public list already forces is_active=True).
		is_active = params.get("is_active")
		if is_active is not None and str(is_active).strip() != "":
			flag = str(is_active).strip().lower()
			if flag in {"1", "true", "yes"}:
				queryset = queryset.filter(is_active=True)
			elif flag in {"0", "false", "no"}:
				queryset = queryset.filter(is_active=False)
			else:
				raise ValidationError({"is_active": "Must be true or false."})

		ordering = params.get("ordering")
		if ordering == "price":
			queryset = queryset.order_by("price")
		elif ordering == "-price":
			queryset = queryset.order_by("-price")
		elif ordering == "popularity":
			queryset = queryset.order_by("-sold_count", "-created_at")
		else:
			queryset = queryset.order_by("-created_at")

		return queryset

	def destroy(self, request, *args, **kwargs):
		return Response(
			{"detail": DELETE_VERIFICATION_REQUIRED},
			status=status.HTTP_400_BAD_REQUEST,
		)


class ProductDeleteRequestView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def post(self, request):
		serializer = ProductBulkDeleteSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		challenge = issue_delete_challenge(
			request.user,
			delete_all=serializer.validated_data.get("all", False),
			ids=serializer.validated_data.get("ids") or [],
			slugs=serializer.validated_data.get("slugs") or [],
		)
		return Response(
			{
				"request_id": str(challenge.id),
				"email": mask_email(request.user.email),
				"expires_in_minutes": ProductDeleteChallenge.TTL_MINUTES,
				"product_count": len(challenge.product_ids),
				"all": challenge.delete_all,
				"detail": "Enter the 6-digit code we emailed you to confirm deletion.",
			},
			status=status.HTTP_200_OK,
		)


class ProductDeleteConfirmView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def post(self, request):
		serializer = ProductDeleteConfirmSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		result = confirm_delete_challenge(
			request.user,
			serializer.validated_data["request_id"],
			serializer.validated_data["code"],
		)
		return Response(result, status=status.HTTP_200_OK)


class ProductDeleteResendView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def post(self, request):
		serializer = ProductDeleteResendSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		challenge = ProductDeleteChallenge.objects.filter(
			pk=serializer.validated_data["request_id"],
			user=request.user,
		).first()
		if not challenge:
			raise ValidationError({"detail": "This deletion request is no longer valid."})
		challenge = resend_delete_challenge(request.user, challenge)
		return Response(
			{
				"request_id": str(challenge.id),
				"email": mask_email(request.user.email),
				"expires_in_minutes": ProductDeleteChallenge.TTL_MINUTES,
				"detail": "A new verification code was sent.",
			}
		)


class ProductBulkDeleteView(APIView):
	"""Direct bulk delete is disabled; deletion now requires an emailed code."""

	permission_classes = [IsAdminOrSuperAdmin]

	def post(self, request):
		return Response(
			{"detail": DELETE_VERIFICATION_REQUIRED},
			status=status.HTTP_400_BAD_REQUEST,
		)


class ProductImageUploadView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]
	parser_classes = [MultiPartParser, FormParser]

	def post(self, request, slug):
		product = get_object_or_404(Product, slug=slug)
		serializer = ProductImageWriteSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		validate_image_upload(serializer.validated_data["image"])
		image = serializer.save(product=product)
		if image.is_primary:
			ProductImage.objects.filter(product=product).exclude(pk=image.pk).update(
				is_primary=False
			)
		return Response(ProductImageSerializer(image).data, status=status.HTTP_201_CREATED)

	def delete(self, request, slug, image_id):
		product = get_object_or_404(Product, slug=slug)
		image = get_object_or_404(ProductImage, pk=image_id, product=product)
		image.delete()
		return Response(status=status.HTTP_204_NO_CONTENT)
