from rest_framework import serializers

from products.models import Product

from .models import Discount


class DiscountSerializer(serializers.ModelSerializer):
    product_ids = serializers.PrimaryKeyRelatedField(
        source="products",
        many=True,
        queryset=Product.objects.all(),
        required=False,
    )

    class Meta:
        model = Discount
        fields = [
            "id",
            "name",
            "code",
            "discount_type",
            "value",
            "applies_to_all",
            "product_ids",
            "starts_at",
            "ends_at",
            "is_active",
            "max_uses",
            "times_used",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "times_used", "created_at", "updated_at"]

    def validate(self, attrs):
        discount_type = attrs.get("discount_type", getattr(self.instance, "discount_type", None))
        value = attrs.get("value", getattr(self.instance, "value", None))
        starts_at = attrs.get("starts_at", getattr(self.instance, "starts_at", None))
        ends_at = attrs.get("ends_at", getattr(self.instance, "ends_at", None))
        if value is not None and value <= 0:
            raise serializers.ValidationError({"value": "Value must be greater than zero."})
        if discount_type == Discount.DiscountType.PERCENT and value is not None and value > 100:
            raise serializers.ValidationError({"value": "Percent cannot exceed 100."})
        if discount_type == Discount.DiscountType.AMOUNT and value is not None and value > 1_000_000:
            raise serializers.ValidationError({"value": "Fixed amount cannot exceed 1,000,000 ETB."})
        # Free / near-free codes must be usage-capped to prevent inventory drain.
        max_uses = attrs.get("max_uses", getattr(self.instance, "max_uses", None))
        if (
            discount_type == Discount.DiscountType.PERCENT
            and value is not None
            and value >= 100
            and max_uses is None
        ):
            raise serializers.ValidationError(
                {"max_uses": "100% discount codes require a max_uses cap."}
            )
        if starts_at and ends_at and ends_at < starts_at:
            raise serializers.ValidationError({"ends_at": "End must be after start."})
        return attrs


class DiscountValidateSerializer(serializers.Serializer):
    code = serializers.CharField()
    product_ids = serializers.ListField(
        child=serializers.IntegerField(), required=False, default=list
    )
    quantities = serializers.ListField(
        child=serializers.IntegerField(min_value=1), required=False, default=list
    )


class DiscountPreviewSerializer(serializers.Serializer):
    code = serializers.CharField()
    name = serializers.CharField()
    discount_type = serializers.CharField()
    value = serializers.DecimalField(max_digits=12, decimal_places=2)
    valid = serializers.BooleanField(required=False)
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    savings = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    total = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
