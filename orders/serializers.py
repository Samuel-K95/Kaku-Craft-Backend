from decimal import Decimal

from rest_framework import serializers

from products.permissions import ADMIN_ROLES

from .models import (
	Cart,
	CartItem,
	CustomOrder,
	CustomOrderPaymentProof,
	Order,
	OrderItem,
	PaymentProof,
)
from .services import add_to_cart, create_order_from_cart


class CartItemSerializer(serializers.ModelSerializer):
	product_name = serializers.CharField(source="product.name", read_only=True)
	product_slug = serializers.CharField(source="product.slug", read_only=True)
	product_image = serializers.SerializerMethodField()
	stock_quantity = serializers.IntegerField(source="product.stock_quantity", read_only=True)
	production_days = serializers.IntegerField(source="product.production_days", read_only=True)
	list_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
	unit_price = serializers.SerializerMethodField()
	discount_percent = serializers.SerializerMethodField()
	subtotal = serializers.SerializerMethodField()

	class Meta:
		model = CartItem
		fields = [
			"id",
			"product",
			"product_name",
			"product_slug",
			"product_image",
			"size",
			"stock_quantity",
			"production_days",
			"quantity",
			"list_price",
			"unit_price",
			"discount_percent",
			"subtotal",
			"created_at",
			"updated_at",
		]
		read_only_fields = ["id", "created_at", "updated_at"]

	def _priced(self, obj):
		from discounts.services import discount_index_from_context

		return obj.priced(discount_index_from_context(self.context))

	def get_unit_price(self, obj):
		return str(self._priced(obj)[0])

	def get_discount_percent(self, obj):
		discount = self._priced(obj)[1]
		return str(discount.percent) if discount else "0.00"

	def get_subtotal(self, obj):
		return str((self._priced(obj)[0] * obj.quantity).quantize(Decimal("0.01")))

	def get_product_image(self, obj):
		images = getattr(obj.product, "images", None)
		if images is None:
			return ""
		primary = images.filter(is_primary=True).first() or images.first()
		if not primary or not primary.image:
			return ""
		request = self.context.get("request")
		url = primary.image.url
		if request is not None:
			return request.build_absolute_uri(url)
		return url


class CartSerializer(serializers.ModelSerializer):
	items = CartItemSerializer(many=True, read_only=True)
	total_price = serializers.SerializerMethodField()
	item_count = serializers.IntegerField(read_only=True)

	class Meta:
		model = Cart
		fields = ["id", "items", "total_price", "item_count", "updated_at"]
		read_only_fields = fields

	def get_total_price(self, cart):
		from discounts.services import discount_index_from_context

		index = discount_index_from_context(self.context)
		total = sum(
			(item.priced(index)[0] * item.quantity for item in cart.items.select_related("product")),
			Decimal("0.00"),
		)
		return str(total.quantize(Decimal("0.01")))


class AddToCartSerializer(serializers.Serializer):
	product_id = serializers.IntegerField()
	quantity = serializers.IntegerField(min_value=1, default=1)
	size = serializers.CharField(required=False, allow_blank=True, default="", max_length=16)

	def create(self, validated_data):
		user = self.context["request"].user
		return add_to_cart(
			user,
			validated_data["product_id"],
			validated_data.get("quantity", 1),
			size=validated_data.get("size", ""),
		)


class UpdateCartItemSerializer(serializers.Serializer):
	quantity = serializers.IntegerField(min_value=1)


# Pay data is private between the studio and the expert; customers never see it.
EXPERT_PAY_FIELDS = (
	"expert_fee",
	"expert_payout_status",
	"expert_paid_at",
	"expert_payment_method",
	"expert_payment_note",
)


class OrderItemSerializer(serializers.ModelSerializer):
	production_status = serializers.CharField(read_only=True)
	expert_payout_status = serializers.CharField(read_only=True)
	effective_production_days = serializers.IntegerField(read_only=True)
	estimated_days_remaining = serializers.IntegerField(read_only=True, allow_null=True)
	assigned_expert_name = serializers.CharField(
		source="assigned_expert.full_name", read_only=True, allow_null=True
	)

	class Meta:
		model = OrderItem
		fields = [
			"id",
			"product",
			"product_name",
			"size",
			"unit_price",
			"list_price",
			"discount_percent",
			"discount_name",
			"quantity",
			"line_total",
			"assigned_expert",
			"assigned_expert_name",
			"assigned_at",
			"queue_entered_at",
			"production_days_base",
			"production_days_override",
			"effective_production_days",
			"estimated_ready_at",
			"queue_position",
			"estimated_days_remaining",
			"estimated_completion_days",
			"expert_started_at",
			"expert_completed_at",
			"production_status",
			*EXPERT_PAY_FIELDS,
		]
		read_only_fields = fields

	def to_representation(self, instance):
		data = super().to_representation(instance)
		request = self.context.get("request")
		if getattr(getattr(request, "user", None), "role", None) not in ADMIN_ROLES:
			for field in EXPERT_PAY_FIELDS:
				data.pop(field, None)
		return data


class ExpertJobSerializer(serializers.ModelSerializer):
	"""Order line as an expert desk job, with parent order context."""

	production_status = serializers.CharField(read_only=True)
	effective_production_days = serializers.IntegerField(read_only=True)
	estimated_days_remaining = serializers.IntegerField(read_only=True, allow_null=True)
	assigned_expert_name = serializers.CharField(
		source="assigned_expert.full_name", read_only=True, allow_null=True
	)
	order_id = serializers.IntegerField(source="order.id", read_only=True)
	order_status = serializers.CharField(source="order.status", read_only=True)
	shipping_address = serializers.CharField(source="order.shipping_address", read_only=True)
	notes = serializers.CharField(source="order.notes", read_only=True)
	has_minimum_deposit = serializers.BooleanField(
		source="order.has_minimum_deposit", read_only=True
	)
	created_at = serializers.DateTimeField(source="order.created_at", read_only=True)
	expert_payout_status = serializers.CharField(read_only=True)

	class Meta:
		model = OrderItem
		fields = [
			"id",
			"order_id",
			"order_status",
			"product",
			"product_name",
			"size",
			"quantity",
			"unit_price",
			"line_total",
			"shipping_address",
			"notes",
			"has_minimum_deposit",
			"assigned_expert",
			"assigned_expert_name",
			"assigned_at",
			"queue_entered_at",
			"production_days_base",
			"production_days_override",
			"effective_production_days",
			"estimated_ready_at",
			"queue_position",
			"estimated_days_remaining",
			"estimated_completion_days",
			"expert_started_at",
			"expert_completed_at",
			"production_status",
			"created_at",
			*EXPERT_PAY_FIELDS,
		]
		read_only_fields = fields


class PaymentProofSerializer(serializers.ModelSerializer):
	class Meta:
		model = PaymentProof
		fields = [
			"id",
			"order",
			"image",
			"amount",
			"kind",
			"method",
			"status",
			"customer_note",
			"admin_note",
			"reviewed_at",
			"created_at",
		]
		read_only_fields = [
			"id",
			"order",
			"method",
			"status",
			"admin_note",
			"reviewed_at",
			"created_at",
		]


class PaymentProofCreateSerializer(serializers.ModelSerializer):
	note = serializers.CharField(required=False, allow_blank=True, write_only=True, default="")

	class Meta:
		model = PaymentProof
		fields = ["image", "amount", "kind", "customer_note", "note"]
		extra_kwargs = {
			"customer_note": {"required": False, "allow_blank": True},
			"image": {"required": True, "allow_null": False},
		}

	def validate_amount(self, value):
		if value <= 0:
			raise serializers.ValidationError("Amount must be greater than zero.")
		return value

	def validate(self, attrs):
		note = attrs.pop("note", "") or ""
		if note and not attrs.get("customer_note"):
			attrs["customer_note"] = note
		order = self.context.get("order")
		kind = attrs.get("kind") or PaymentProof.PaymentKind.DEPOSIT
		amount = attrs.get("amount")
		if order is not None and amount is not None:
			from .services import pending_proof_reserved

			remaining = (order.remaining_amount - pending_proof_reserved(order)).quantize(
				Decimal("0.01")
			)
			if remaining < 0:
				remaining = Decimal("0.00")
			if amount > remaining:
				raise serializers.ValidationError(
					{"amount": f"Amount cannot exceed remaining balance ({remaining})."}
				)
			if not order.has_minimum_deposit:
				deposit = order.deposit_required
				covered = (order.amount_paid + pending_proof_reserved(order)).quantize(
					Decimal("0.01")
				)
				shortfall = (deposit - covered).quantize(Decimal("0.01"))
				# Floor applies to remaining deposit shortfall once pending proofs count.
				if shortfall > 0 and amount < shortfall:
					raise serializers.ValidationError(
						{
							"amount": (
								f"Payment proof must be at least {shortfall} "
								f"to reach the 50% deposit ({deposit})."
							)
						}
					)
		return attrs

	def create(self, validated_data):
		validated_data.pop("note", None)
		return super().create(validated_data)


class PaymentProofReviewSerializer(serializers.Serializer):
	approve = serializers.BooleanField()
	admin_note = serializers.CharField(required=False, allow_blank=True, default="")


class OrderCustomerSerializer(serializers.Serializer):
	id = serializers.IntegerField()
	full_name = serializers.CharField()
	email = serializers.SerializerMethodField()
	phone = serializers.CharField()

	def get_email(self, user):
		return "" if user.has_placeholder_email else user.email


class OrderSerializer(serializers.ModelSerializer):
	items = OrderItemSerializer(many=True, read_only=True)
	payment_proofs = PaymentProofSerializer(many=True, read_only=True)
	customer = OrderCustomerSerializer(source="user", read_only=True)
	placed_by_name = serializers.CharField(source="placed_by.full_name", read_only=True, default=None)
	remaining_amount = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
	deposit_required = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)
	has_minimum_deposit = serializers.BooleanField(read_only=True)
	is_fully_paid = serializers.BooleanField(read_only=True)
	production_status = serializers.CharField(read_only=True)

	class Meta:
		model = Order
		fields = [
			"id",
			"status",
			"total_price",
			"amount_paid",
			"remaining_amount",
			"deposit_required",
			"has_minimum_deposit",
			"is_fully_paid",
			"shipping_address",
			"notes",
			"channel",
			"customer",
			"placed_by_name",
			"items",
			"payment_proofs",
			"production_status",
			"created_at",
			"updated_at",
		]
		read_only_fields = [
			"id",
			"status",
			"channel",
			"total_price",
			"amount_paid",
			"production_status",
			"created_at",
			"updated_at",
		]


class AssignExpertSerializer(serializers.Serializer):
	expert_id = serializers.IntegerField()
	expert_fee = serializers.DecimalField(
		max_digits=10, decimal_places=2, min_value=Decimal("0"), required=False, allow_null=True
	)


class ExpertFeeSerializer(serializers.Serializer):
	expert_fee = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0"))


EXPERT_PAYMENT_METHODS = ("cash", "bank_transfer", "mobile_money", "other")


class MarkExpertPaidSerializer(serializers.Serializer):
	item_ids = serializers.ListField(child=serializers.IntegerField(), allow_empty=False, max_length=500)
	method = serializers.ChoiceField(choices=EXPERT_PAYMENT_METHODS, default="cash")
	note = serializers.CharField(required=False, allow_blank=True, default="", max_length=255)


class MarkExpertUnpaidSerializer(serializers.Serializer):
	item_ids = serializers.ListField(child=serializers.IntegerField(), allow_empty=False, max_length=500)


class ExpertPayoutSerializer(serializers.ModelSerializer):
	"""One order line as a payout row for the admin ledger and the expert's earnings."""

	order_id = serializers.IntegerField(source="order.id", read_only=True)
	order_status = serializers.CharField(source="order.status", read_only=True)
	expert_id = serializers.IntegerField(source="assigned_expert_id", read_only=True)
	expert_name = serializers.CharField(source="assigned_expert.full_name", read_only=True, default=None)
	paid_by_name = serializers.CharField(source="expert_paid_by.full_name", read_only=True, default=None)
	production_status = serializers.CharField(read_only=True)
	expert_payout_status = serializers.CharField(read_only=True)

	class Meta:
		model = OrderItem
		fields = [
			"id",
			"order_id",
			"order_status",
			"product_name",
			"size",
			"quantity",
			"expert_id",
			"expert_name",
			"assigned_at",
			"expert_completed_at",
			"production_status",
			"expert_fee",
			"expert_payout_status",
			"expert_paid_at",
			"paid_by_name",
			"expert_payment_method",
			"expert_payment_note",
		]
		read_only_fields = fields


class ExpertStartSerializer(serializers.Serializer):
	days = serializers.IntegerField(min_value=1, max_value=365)


class CreateOrderSerializer(serializers.Serializer):
	shipping_address = serializers.CharField(required=False, allow_blank=True, default="")
	notes = serializers.CharField(required=False, allow_blank=True, default="")

	def create(self, validated_data):
		return create_order_from_cart(
			self.context["request"].user,
			shipping_address=validated_data.get("shipping_address", ""),
			notes=validated_data.get("notes", ""),
		)


class AdminOrderLineSerializer(serializers.Serializer):
	product_id = serializers.IntegerField()
	size = serializers.CharField(required=False, allow_blank=True, default="")
	quantity = serializers.IntegerField(min_value=1, max_value=999)


class AdminNewCustomerSerializer(serializers.Serializer):
	full_name = serializers.CharField(max_length=255)
	phone = serializers.CharField(max_length=32, required=False, allow_blank=True, default="")
	email = serializers.EmailField(required=False, allow_blank=True, default="")


class AdminPaymentSerializer(serializers.Serializer):
	amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
	method = serializers.ChoiceField(
		choices=[c for c in PaymentProof.Method.choices if c[0] != PaymentProof.Method.RECEIPT],
		default=PaymentProof.Method.CASH,
	)
	note = serializers.CharField(required=False, allow_blank=True, default="")


class AdminCreateOrderSerializer(serializers.Serializer):
	customer_id = serializers.IntegerField(required=False)
	new_customer = AdminNewCustomerSerializer(required=False)
	items = AdminOrderLineSerializer(many=True, allow_empty=False)
	channel = serializers.ChoiceField(
		choices=[c for c in Order.Channel.choices if c[0] != Order.Channel.ONLINE],
		default=Order.Channel.PHONE,
	)
	shipping_address = serializers.CharField(required=False, allow_blank=True, default="")
	notes = serializers.CharField(required=False, allow_blank=True, default="")
	payment = AdminPaymentSerializer(required=False)

	def validate(self, attrs):
		has_existing = attrs.get("customer_id") is not None
		has_new = attrs.get("new_customer") is not None
		if has_existing == has_new:
			raise serializers.ValidationError(
				{"customer": "Choose an existing customer or enter a new one."}
			)
		return attrs


class AdminOrderStatusSerializer(serializers.Serializer):
	status = serializers.ChoiceField(choices=Order.Status.choices)
	admin_note = serializers.CharField(required=False, allow_blank=True, default="")


class CustomOrderStatusSerializer(serializers.Serializer):
	"""Admin-driven custom order status flips (subset of CustomOrder.Status)."""

	status = serializers.ChoiceField(
		choices=[
			CustomOrder.Status.IN_PROGRESS,
			CustomOrder.Status.COMPLETED,
		]
	)


class ExpertWorkloadSerializer(serializers.Serializer):
	expert_id = serializers.IntegerField()
	expert_name = serializers.CharField()
	expert_email = serializers.EmailField()
	open_jobs = serializers.IntegerField()
	projected_clear_date = serializers.CharField(allow_null=True, required=False)
	total_production_days = serializers.IntegerField()


class CustomOrderPaymentProofSerializer(serializers.ModelSerializer):
	class Meta:
		model = CustomOrderPaymentProof
		fields = [
			"id",
			"custom_order",
			"image",
			"amount",
			"status",
			"customer_note",
			"admin_note",
			"reviewed_at",
			"created_at",
		]
		read_only_fields = fields


class CustomOrderSerializer(serializers.ModelSerializer):
	payment_proofs = CustomOrderPaymentProofSerializer(many=True, read_only=True)
	remaining_amount = serializers.DecimalField(
		max_digits=12, decimal_places=2, read_only=True, allow_null=True
	)
	deposit_required = serializers.DecimalField(
		max_digits=12, decimal_places=2, read_only=True, allow_null=True
	)
	has_minimum_deposit = serializers.BooleanField(read_only=True)
	customer_id = serializers.IntegerField(read_only=True)
	customer_email = serializers.EmailField(source="customer.email", read_only=True)
	customer_name = serializers.CharField(source="customer.full_name", read_only=True)

	class Meta:
		model = CustomOrder
		fields = [
			"id",
			"customer_id",
			"customer_email",
			"customer_name",
			"reference_image",
			"description",
			"quoted_price",
			"amount_paid",
			"remaining_amount",
			"deposit_required",
			"has_minimum_deposit",
			"status",
			"admin_note",
			"customer_confirmed",
			"payment_proofs",
			"created_at",
			"updated_at",
		]
		read_only_fields = [
			"id",
			"customer_id",
			"customer_email",
			"customer_name",
			"quoted_price",
			"amount_paid",
			"status",
			"admin_note",
			"customer_confirmed",
			"created_at",
			"updated_at",
		]


class CustomOrderCreateSerializer(serializers.ModelSerializer):
	class Meta:
		model = CustomOrder
		fields = ["reference_image", "description"]


class CustomOrderQuoteSerializer(serializers.Serializer):
	quoted_price = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
	admin_note = serializers.CharField(required=False, allow_blank=True, default="")


class CustomOrderDecisionSerializer(serializers.Serializer):
	approve = serializers.BooleanField()
	quoted_price = serializers.DecimalField(
		max_digits=12,
		decimal_places=2,
		min_value=Decimal("0.01"),
		required=False,
	)
	admin_note = serializers.CharField(required=False, allow_blank=True, default="")


class CustomOrderPaymentProofCreateSerializer(serializers.ModelSerializer):
	note = serializers.CharField(required=False, allow_blank=True, write_only=True)

	class Meta:
		model = CustomOrderPaymentProof
		fields = ["image", "amount", "customer_note", "note"]
		extra_kwargs = {"customer_note": {"required": False, "allow_blank": True}}

	def validate_amount(self, value):
		if value <= 0:
			raise serializers.ValidationError("Amount must be greater than zero.")
		return value

	def validate(self, attrs):
		note = attrs.pop("note", None)
		if note and not attrs.get("customer_note"):
			attrs["customer_note"] = note
		custom_order = self.context.get("custom_order")
		amount = attrs.get("amount")
		if custom_order is None or amount is None:
			return attrs
		remaining = custom_order.remaining_amount
		if remaining is None:
			raise serializers.ValidationError({"amount": "Quote is required before payment."})
		pending = Decimal("0.00")
		for row in custom_order.payment_proofs.filter(
			status=CustomOrderPaymentProof.VerificationStatus.PENDING
		):
			pending += row.amount
		available = (remaining - pending).quantize(Decimal("0.01"))
		if available < 0:
			available = Decimal("0.00")
		if amount > available:
			raise serializers.ValidationError(
				{"amount": f"Amount cannot exceed remaining balance ({available})."}
			)
		if not custom_order.has_minimum_deposit:
			deposit = custom_order.deposit_required
			if deposit is not None:
				covered = (custom_order.amount_paid + pending).quantize(Decimal("0.01"))
				shortfall = (deposit - covered).quantize(Decimal("0.01"))
				if shortfall > 0 and amount < shortfall:
					raise serializers.ValidationError(
						{
							"amount": (
								f"Deposit proof must be at least {shortfall} "
								f"to reach the 50% deposit ({deposit})."
							)
						}
					)
		return attrs
