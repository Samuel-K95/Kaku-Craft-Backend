import re

from rest_framework import serializers

from .models import Category, Product, ProductImage, ProductSizeVariant

HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")


def normalize_colors(value):
    if value is None:
        return []
    if not isinstance(value, list):
        raise serializers.ValidationError("Colors must be a list of hex strings.")
    cleaned = []
    for item in value:
        if not isinstance(item, str):
            raise serializers.ValidationError("Each color must be a hex string like #B85D43.")
        hex_value = item.strip()
        if not hex_value:
            continue
        if not HEX_COLOR_RE.match(hex_value):
            raise serializers.ValidationError(
                f"Invalid color '{item}'. Use hex values like #B85D43."
            )
        cleaned.append(hex_value.upper() if len(hex_value) == 7 else hex_value)
    return cleaned


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ["id", "image", "alt_text", "is_primary"]
        read_only_fields = ["id"]


class ProductSizeVariantSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductSizeVariant
        fields = ["id", "size", "stock_quantity"]
        read_only_fields = ["id"]


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description", "is_active", "created_at", "updated_at"]
        read_only_fields = ["id", "slug", "created_at", "updated_at"]


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    category_slug = serializers.CharField(source="category.slug", read_only=True)
    images = ProductImageSerializer(many=True, read_only=True)
    size_variants = ProductSizeVariantSerializer(many=True, read_only=True)
    sale_price = serializers.SerializerMethodField()
    discount = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id",
            "category",
            "category_name",
            "category_slug",
            "name",
            "slug",
            "description",
            "price",
            "sale_price",
            "discount",
            "size",
            "stock_quantity",
            "production_days",
            "source_key",
            "status",
            "is_active",
            "sold_count",
            "colors",
            "social_links",
            "images",
            "size_variants",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "slug", "sold_count", "created_at", "updated_at"]

    def _sale(self, obj):
        from discounts.services import discount_index_from_context

        return discount_index_from_context(self.context).sale_price(obj)

    def get_sale_price(self, obj):
        return str(self._sale(obj)[0])

    def get_discount(self, obj):
        from discounts.serializers import ProductDiscountSerializer

        discount = self._sale(obj)[1]
        return ProductDiscountSerializer(discount).data if discount else None


class ProductBulkDeleteSerializer(serializers.Serializer):
    all = serializers.BooleanField(required=False, default=False)
    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
        allow_empty=False,
        max_length=1000,
    )
    slugs = serializers.ListField(
        child=serializers.SlugField(),
        required=False,
        allow_empty=False,
        max_length=1000,
    )

    def validate(self, attrs):
        delete_all = attrs.get("all", False)
        ids = attrs.get("ids") or []
        slugs = attrs.get("slugs") or []
        if delete_all and (ids or slugs):
            raise serializers.ValidationError(
                "Send all=true or selected ids/slugs, not both."
            )
        if not delete_all and not ids and not slugs:
            raise serializers.ValidationError("Provide all=true, ids, or slugs.")
        return attrs


class ProductDeleteConfirmSerializer(serializers.Serializer):
    request_id = serializers.UUIDField()
    code = serializers.CharField(max_length=12)


class ProductDeleteResendSerializer(serializers.Serializer):
    request_id = serializers.UUIDField()


class ProductWriteSerializer(serializers.ModelSerializer):
    size_variants = ProductSizeVariantSerializer(many=True, required=False)

    class Meta:
        model = Product
        fields = [
            "id",
            "category",
            "name",
            "slug",
            "description",
            "price",
            "size",
            "stock_quantity",
            "production_days",
            "source_key",
            "status",
            "is_active",
            "colors",
            "social_links",
            "size_variants",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_price(self, value):
        if value is None or value <= 0:
            raise serializers.ValidationError("Product price must be greater than zero.")
        return value

    def validate_colors(self, value):
        return normalize_colors(value)

    def _sync_variants(self, product, variants_data):
        if variants_data is None:
            return
        seen = set()
        for item in variants_data:
            size = item["size"]
            stock = item.get("stock_quantity", 0)
            variant, _ = ProductSizeVariant.objects.update_or_create(
                product=product,
                size=size,
                defaults={"stock_quantity": stock},
            )
            seen.add(variant.pk)
        ProductSizeVariant.objects.filter(product=product).exclude(pk__in=seen).delete()
        # Clothing: product stock is the sum of sizes. Non-clothing sends [] and
        # keeps stock_quantity from the create/update payload.
        if variants_data:
            total = sum(
                ProductSizeVariant.objects.filter(product=product).values_list(
                    "stock_quantity", flat=True
                )
            )
            product.stock_quantity = total
            product.save(update_fields=["stock_quantity", "status", "updated_at"])

    def create(self, validated_data):
        variants_data = validated_data.pop("size_variants", None)
        product = super().create(validated_data)
        if variants_data is not None:
            self._sync_variants(product, variants_data)
        return product

    def update(self, instance, validated_data):
        variants_data = validated_data.pop("size_variants", None)
        product = super().update(instance, validated_data)
        if variants_data is not None:
            self._sync_variants(product, variants_data)
        return product


class ProductImageWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = ["id", "image", "alt_text", "is_primary"]
        read_only_fields = ["id"]
