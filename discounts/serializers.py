from rest_framework import serializers

from products.models import Category, Product

from .models import Discount


class DiscountSerializer(serializers.ModelSerializer):
    product_ids = serializers.PrimaryKeyRelatedField(
        source="products",
        many=True,
        queryset=Product.objects.all(),
        required=False,
    )
    category_ids = serializers.PrimaryKeyRelatedField(
        source="categories",
        many=True,
        queryset=Category.objects.all(),
        required=False,
    )
    status = serializers.CharField(read_only=True)

    class Meta:
        model = Discount
        fields = [
            "id",
            "name",
            "percent",
            "applies_to_all",
            "product_ids",
            "category_ids",
            "starts_at",
            "ends_at",
            "is_active",
            "status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "status", "created_at", "updated_at"]

    def validate(self, attrs):
        instance = self.instance
        starts_at = attrs.get("starts_at", getattr(instance, "starts_at", None))
        ends_at = attrs.get("ends_at", getattr(instance, "ends_at", None))
        if starts_at and ends_at and ends_at <= starts_at:
            raise serializers.ValidationError({"ends_at": "End must be after start."})

        applies_to_all = attrs.get("applies_to_all", getattr(instance, "applies_to_all", False))
        products = attrs.get("products")
        categories = attrs.get("categories")
        if products is None and instance is not None:
            products = list(instance.products.all())
        if categories is None and instance is not None:
            categories = list(instance.categories.all())
        if not applies_to_all and not products and not categories:
            raise serializers.ValidationError(
                {"scope": "Choose products or categories, or apply to the whole catalog."}
            )
        if applies_to_all:
            attrs["products"] = []
            attrs["categories"] = []
        return attrs


class ProductDiscountSerializer(serializers.Serializer):
    """Sale info embedded on products/cart lines; null when no sale applies."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    percent = serializers.DecimalField(max_digits=5, decimal_places=2)
    ends_at = serializers.DateTimeField()
