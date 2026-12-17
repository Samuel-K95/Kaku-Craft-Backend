from decimal import Decimal

from django.conf import settings
from django.core.validators import FileExtensionValidator, MinValueValidator
from django.db import models

from products.models import Product


class Cart(models.Model):
	user = models.OneToOneField(
		settings.AUTH_USER_MODEL,
		on_delete=models.CASCADE,
		related_name="cart",
	)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	def __str__(self):
		return f"Cart<{self.user_id}>"

	@property
	def total_price(self):
		return sum((item.subtotal for item in self.items.select_related("product")), Decimal("0.00"))

	@property
	def item_count(self):
		return sum(item.quantity for item in self.items.all())


class CartItem(models.Model):
	cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
	product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="cart_items")
	# Empty when the product has no size variants; otherwise Medium/Large/XL/XXL.
	size = models.CharField(max_length=16, blank=True, default="")
	quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		constraints = [
			models.UniqueConstraint(
				fields=["cart", "product", "size"],
				name="uniq_cart_product_size",
			),
		]

	def __str__(self):
		size_bit = f" {self.size}" if self.size else ""
		return f"{self.product_id}{size_bit} x{self.quantity}"

	def priced(self, index=None):
		"""(unit price after any running sale, applied discount or None)."""
		from discounts.services import build_discount_index

		return (index or build_discount_index()).sale_price(self.product)

	@property
	def list_price(self):
		return self.product.price

	@property
	def unit_price(self):
		return self.priced()[0]

	@property
	def subtotal(self):
		return self.unit_price * self.quantity


class Order(models.Model):
	class Status(models.TextChoices):
		PENDING_PAYMENT = "pending_payment", "Pending Payment"
		PAYMENT_SUBMITTED = "payment_submitted", "Payment Submitted"
		PAYMENT_VERIFIED = "payment_verified", "Payment Verified"
		IN_PROGRESS = "in_progress", "In Progress"
		DELIVERED = "delivered", "Delivered"
		COMPLETED = "completed", "Completed"
		CANCELLED = "cancelled", "Cancelled"

	class Channel(models.TextChoices):
		ONLINE = "online", "Online"
		PHONE = "phone", "Phone"
		INSTAGRAM = "instagram", "Instagram"
		TELEGRAM = "telegram", "Telegram"
		TIKTOK = "tiktok", "TikTok"
		WALK_IN = "walk_in", "Walk-in"
		OTHER = "other", "Other"

	user = models.ForeignKey(
		settings.AUTH_USER_MODEL,
		on_delete=models.CASCADE,
		related_name="orders",
	)
	channel = models.CharField(max_length=16, choices=Channel.choices, default=Channel.ONLINE)
	# Admin who entered the order on the customer's behalf; null for self-checkout.
	placed_by = models.ForeignKey(
		settings.AUTH_USER_MODEL,
		on_delete=models.SET_NULL,
		null=True,
		blank=True,
		related_name="placed_orders",
	)
	status = models.CharField(max_length=32, choices=Status.choices, default=Status.PENDING_PAYMENT)
	total_price = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
	amount_paid = models.DecimalField(
		max_digits=12,
		decimal_places=2,
		default=Decimal("0.00"),
		validators=[MinValueValidator(0)],
	)
	notes = models.TextField(blank=True)
	shipping_address = models.TextField(blank=True)
	# True after production path has taken inventory; cancel restores when set.
	stock_adjusted = models.BooleanField(default=False)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		ordering = ["-created_at"]
		indexes = [
			models.Index(fields=["status"]),
			models.Index(fields=["created_at"]),
			models.Index(fields=["user", "status"]),
		]

	def __str__(self):
		return f"Order#{self.pk} ({self.status})"

	@property
	def remaining_amount(self):
		remaining = self.total_price - self.amount_paid
		return remaining if remaining > 0 else Decimal("0.00")

	@property
	def deposit_required(self):
		return (self.total_price * Decimal("0.50")).quantize(Decimal("0.01"))

	@property
	def has_minimum_deposit(self):
		return self.amount_paid >= self.deposit_required

	@property
	def is_fully_paid(self):
		return self.amount_paid >= self.total_price

	@property
	def production_status(self):
		"""Aggregate line production for order-level badges."""
		if self.status == self.Status.CANCELLED:
			return "not_started"
		if self.status in {self.Status.DELIVERED, self.Status.COMPLETED}:
			return "completed"
		items = list(self.items.all())
		if not items:
			return "not_started"
		if all(item.production_status == "completed" for item in items):
			return "completed"
		if any(item.production_status == "in_progress" for item in items):
			return "in_progress"
		if any(item.expert_started_at for item in items):
			return "in_progress"
		return "not_started"

	@property
	def all_items_completed(self) -> bool:
		items = list(self.items.all())
		if not items:
			return False
		return all(item.expert_completed_at is not None for item in items)


class OrderItem(models.Model):
	order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
	product = models.ForeignKey(
		Product,
		on_delete=models.SET_NULL,
		null=True,
		blank=True,
		related_name="order_items",
	)
	product_name = models.CharField(max_length=180)
	size = models.CharField(max_length=16, blank=True, default="")
	unit_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
	# Price before the sale; equals unit_price when no discount applied.
	list_price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
	discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal("0.00"))
	discount_name = models.CharField(max_length=120, blank=True, default="")
	quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
	line_total = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
	# True when the line was inventory-backed at checkout (not made-to-order).
	stock_required = models.BooleanField(default=False)
	# Units actually deducted from inventory (0 for made-to-order / OOS skips).
	stock_taken = models.PositiveIntegerField(default=0)

	# Per-line expert job / FIFO queue
	assigned_expert = models.ForeignKey(
		settings.AUTH_USER_MODEL,
		on_delete=models.SET_NULL,
		null=True,
		blank=True,
		related_name="assigned_order_items",
	)
	assigned_at = models.DateTimeField(null=True, blank=True)
	queue_entered_at = models.DateTimeField(null=True, blank=True)
	production_days_base = models.PositiveIntegerField(null=True, blank=True)
	production_days_override = models.PositiveIntegerField(null=True, blank=True)
	estimated_ready_at = models.DateField(null=True, blank=True)
	queue_position = models.PositiveIntegerField(null=True, blank=True)
	estimated_completion_days = models.PositiveIntegerField(null=True, blank=True)
	expert_started_at = models.DateTimeField(null=True, blank=True)
	expert_completed_at = models.DateTimeField(null=True, blank=True)

	# What the studio owes the assigned expert for this line (admin-only data).
	expert_fee = models.DecimalField(
		max_digits=10, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)]
	)
	expert_paid_at = models.DateTimeField(null=True, blank=True)
	expert_paid_by = models.ForeignKey(
		settings.AUTH_USER_MODEL,
		on_delete=models.SET_NULL,
		null=True,
		blank=True,
		related_name="expert_payouts_made",
	)
	expert_payment_method = models.CharField(max_length=20, blank=True, default="")
	expert_payment_note = models.CharField(max_length=255, blank=True, default="")

	class PayoutStatus(models.TextChoices):
		UNSET = "unset", "No fee set"
		PENDING = "pending", "In production"
		DUE = "due", "Due"
		PAID = "paid", "Paid"

	class Meta:
		indexes = [
			models.Index(fields=["assigned_expert", "queue_entered_at"]),
			models.Index(fields=["assigned_expert", "queue_position"]),
			models.Index(fields=["assigned_expert", "expert_paid_at"]),
		]

	def __str__(self):
		size_bit = f" ({self.size})" if self.size else ""
		return f"{self.product_name}{size_bit} x{self.quantity}"

	@property
	def production_status(self):
		order = self.order
		if order.status == Order.Status.CANCELLED:
			return "not_started"
		if self.expert_completed_at or order.status in {
			Order.Status.DELIVERED,
			Order.Status.COMPLETED,
		}:
			return "completed"
		if self.expert_started_at:
			return "in_progress"
		return "not_started"

	@property
	def expert_payout_status(self):
		if self.expert_paid_at:
			return self.PayoutStatus.PAID
		if self.expert_fee is None:
			return self.PayoutStatus.UNSET
		if self.expert_completed_at or self.production_status == "completed":
			return self.PayoutStatus.DUE
		return self.PayoutStatus.PENDING

	@property
	def effective_production_days(self):
		"""Job length for queue math: override → base → product → default 14."""
		if self.production_days_override is not None:
			return self.production_days_override
		if self.production_days_base is not None:
			return self.production_days_base
		if self.product_id and self.product is not None:
			days = int(self.product.production_days or 0)
			if days > 0:
				return days
		return 14

	@property
	def estimated_days_remaining(self):
		from django.utils import timezone

		if not self.estimated_ready_at:
			return None
		delta = (self.estimated_ready_at - timezone.localdate()).days
		return max(0, delta)


class PaymentProof(models.Model):
	class VerificationStatus(models.TextChoices):
		PENDING = "pending", "Pending"
		APPROVED = "approved", "Approved"
		REJECTED = "rejected", "Rejected"

	class PaymentKind(models.TextChoices):
		DEPOSIT = "deposit", "Deposit"
		REMAINING = "remaining", "Remaining"
		FULL = "full", "Full"

	class Method(models.TextChoices):
		RECEIPT = "receipt", "Receipt upload"
		BANK_TRANSFER = "bank_transfer", "Bank transfer"
		MOBILE_MONEY = "mobile_money", "Mobile money"
		CASH = "cash", "Cash"
		OTHER = "other", "Other"

	order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="payment_proofs")
	uploaded_by = models.ForeignKey(
		settings.AUTH_USER_MODEL,
		on_delete=models.CASCADE,
		related_name="payment_proofs",
	)
	# Customer uploads always carry a receipt; admin-recorded payments may not.
	image = models.ImageField(
		upload_to="payment_proofs/",
		validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
		blank=True,
		null=True,
	)
	method = models.CharField(max_length=20, choices=Method.choices, default=Method.RECEIPT)
	amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
	kind = models.CharField(max_length=20, choices=PaymentKind.choices, default=PaymentKind.DEPOSIT)
	status = models.CharField(
		max_length=20,
		choices=VerificationStatus.choices,
		default=VerificationStatus.PENDING,
	)
	customer_note = models.TextField(blank=True)
	admin_note = models.TextField(blank=True)
	reviewed_by = models.ForeignKey(
		settings.AUTH_USER_MODEL,
		on_delete=models.SET_NULL,
		null=True,
		blank=True,
		related_name="reviewed_payment_proofs",
	)
	reviewed_at = models.DateTimeField(null=True, blank=True)
	created_at = models.DateTimeField(auto_now_add=True)

	class Meta:
		ordering = ["-created_at"]

	def __str__(self):
		return f"PaymentProof#{self.pk} order={self.order_id} ({self.status})"


class CustomOrder(models.Model):
	class Status(models.TextChoices):
		PENDING_REVIEW = "pending_review", "Pending Review"
		APPROVED = "approved", "Approved"
		REJECTED = "rejected", "Rejected"
		AWAITING_PAYMENT = "awaiting_payment", "Awaiting Payment"
		PAYMENT_SUBMITTED = "payment_submitted", "Payment Submitted"
		IN_PROGRESS = "in_progress", "In Progress"
		COMPLETED = "completed", "Completed"

	customer = models.ForeignKey(
		settings.AUTH_USER_MODEL,
		on_delete=models.CASCADE,
		related_name="custom_orders",
	)
	reference_image = models.ImageField(
		upload_to="custom_orders/",
		validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
	)
	description = models.TextField()
	quoted_price = models.DecimalField(
		max_digits=12,
		decimal_places=2,
		null=True,
		blank=True,
		validators=[MinValueValidator(0)],
	)
	amount_paid = models.DecimalField(
		max_digits=12,
		decimal_places=2,
		default=Decimal("0.00"),
		validators=[MinValueValidator(0)],
	)
	status = models.CharField(max_length=32, choices=Status.choices, default=Status.PENDING_REVIEW)
	admin_note = models.TextField(blank=True)
	customer_confirmed = models.BooleanField(default=False)
	created_at = models.DateTimeField(auto_now_add=True)
	updated_at = models.DateTimeField(auto_now=True)

	class Meta:
		ordering = ["-created_at"]
		indexes = [
			models.Index(fields=["status"]),
			models.Index(fields=["customer", "status"]),
		]

	def __str__(self):
		return f"CustomOrder#{self.pk} ({self.status})"

	@property
	def remaining_amount(self):
		if self.quoted_price is None:
			return None
		remaining = self.quoted_price - self.amount_paid
		return remaining if remaining > 0 else Decimal("0.00")

	@property
	def deposit_required(self):
		if self.quoted_price is None:
			return None
		return (self.quoted_price * Decimal("0.50")).quantize(Decimal("0.01"))

	@property
	def has_minimum_deposit(self):
		deposit = self.deposit_required
		return deposit is not None and self.amount_paid >= deposit


class CustomOrderPaymentProof(models.Model):
	class VerificationStatus(models.TextChoices):
		PENDING = "pending", "Pending"
		APPROVED = "approved", "Approved"
		REJECTED = "rejected", "Rejected"

	custom_order = models.ForeignKey(
		CustomOrder,
		on_delete=models.CASCADE,
		related_name="payment_proofs",
	)
	uploaded_by = models.ForeignKey(
		settings.AUTH_USER_MODEL,
		on_delete=models.CASCADE,
		related_name="custom_payment_proofs",
	)
	image = models.ImageField(
		upload_to="custom_payment_proofs/",
		validators=[FileExtensionValidator(["jpg", "jpeg", "png", "webp"])],
	)
	amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
	status = models.CharField(
		max_length=20,
		choices=VerificationStatus.choices,
		default=VerificationStatus.PENDING,
	)
	customer_note = models.TextField(blank=True)
	admin_note = models.TextField(blank=True)
	reviewed_by = models.ForeignKey(
		settings.AUTH_USER_MODEL,
		on_delete=models.SET_NULL,
		null=True,
		blank=True,
		related_name="reviewed_custom_payment_proofs",
	)
	reviewed_at = models.DateTimeField(null=True, blank=True)
	created_at = models.DateTimeField(auto_now_add=True)

	class Meta:
		ordering = ["-created_at"]
