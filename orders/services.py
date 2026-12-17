from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from products.models import CLOTHING_CATEGORY_SLUGS, Product

from .models import Cart, CartItem, CustomOrder, Order, OrderItem, PaymentProof


ALLOWED_ORDER_TRANSITIONS = {
	Order.Status.PENDING_PAYMENT: {
		Order.Status.PAYMENT_SUBMITTED,
		Order.Status.CANCELLED,
	},
	Order.Status.PAYMENT_SUBMITTED: {
		Order.Status.PAYMENT_VERIFIED,
		Order.Status.PENDING_PAYMENT,
		Order.Status.CANCELLED,
	},
	Order.Status.PAYMENT_VERIFIED: {
		Order.Status.IN_PROGRESS,
		Order.Status.CANCELLED,
	},
	Order.Status.IN_PROGRESS: {
		Order.Status.DELIVERED,
		Order.Status.CANCELLED,
	},
	Order.Status.DELIVERED: {
		Order.Status.COMPLETED,
	},
	Order.Status.COMPLETED: set(),
	Order.Status.CANCELLED: set(),
}

ALLOWED_CUSTOM_ORDER_TRANSITIONS = {
	CustomOrder.Status.PAYMENT_SUBMITTED: {CustomOrder.Status.IN_PROGRESS},
	CustomOrder.Status.AWAITING_PAYMENT: {CustomOrder.Status.IN_PROGRESS},
	CustomOrder.Status.IN_PROGRESS: {CustomOrder.Status.COMPLETED},
	CustomOrder.Status.COMPLETED: set(),
	CustomOrder.Status.PENDING_REVIEW: set(),
	CustomOrder.Status.APPROVED: set(),
	CustomOrder.Status.REJECTED: set(),
}


def get_or_create_cart(user):
	cart, _ = Cart.objects.get_or_create(user=user)
	return cart


SHOPPABLE_STATUSES = (
	Product.ProductStatus.ACTIVE,
	Product.ProductStatus.OUT_OF_STOCK,
)


def _get_shoppable_product(product_id):
	try:
		return Product.objects.get(
			pk=product_id,
			is_active=True,
			status__in=SHOPPABLE_STATUSES,
		)
	except Product.DoesNotExist as exc:
		raise ValidationError({"product_id": "Product not found or unavailable."}) from exc


def _normalize_size(size):
	if size is None:
		return ""
	return str(size).strip()


def _product_uses_sizes(product):
	slug = ""
	category = getattr(product, "category", None)
	if category is not None:
		slug = getattr(category, "slug", "") or ""
	return slug in CLOTHING_CATEGORY_SLUGS


def _resolve_cart_size(product, size):
	"""Require a valid variant size only for clothing with size variants."""
	from products.models import ProductSizeVariant

	size = _normalize_size(size)
	if not _product_uses_sizes(product):
		return ""

	variant_sizes = list(
		ProductSizeVariant.objects.filter(product=product).values_list("size", flat=True)
	)
	if variant_sizes:
		if not size:
			raise ValidationError({"size": "Please select a size for this product."})
		if size not in variant_sizes:
			raise ValidationError(
				{"size": f"Invalid size. Choose one of: {', '.join(variant_sizes)}."}
			)
		return size
	# Clothing without variants configured — size is not used.
	return ""


def _assert_quantity_against_stock(product, quantity, *, size=""):
	"""In-stock items cannot exceed available units; OOS is made-to-order."""
	if product.status == Product.ProductStatus.OUT_OF_STOCK or product.stock_quantity <= 0:
		return
	size = _normalize_size(size)
	if size:
		from products.models import ProductSizeVariant

		variant = ProductSizeVariant.objects.filter(product=product, size=size).first()
		if variant is not None:
			if quantity > variant.stock_quantity:
				raise ValidationError(
					{
						"quantity": (
							f"Only {variant.stock_quantity} unit(s) of "
							f"'{product.name}' ({size}) available."
						)
					}
				)
			return
	if quantity > product.stock_quantity:
		raise ValidationError(
			{
				"quantity": (
					f"Only {product.stock_quantity} unit(s) of '{product.name}' available."
				)
			}
		)


def add_to_cart(user, product_id, quantity=1, size=""):
	if quantity < 1:
		raise ValidationError({"quantity": "Quantity must be at least 1."})

	product = _get_shoppable_product(product_id)
	size = _resolve_cart_size(product, size)
	cart = get_or_create_cart(user)
	item, created = CartItem.objects.get_or_create(
		cart=cart,
		product=product,
		size=size,
		defaults={"quantity": quantity},
	)
	new_qty = quantity if created else item.quantity + quantity
	_assert_quantity_against_stock(product, new_qty, size=size)
	if not created:
		item.quantity = new_qty
		item.save(update_fields=["quantity", "updated_at"])
	return item


@transaction.atomic
def create_order_from_cart(user, *, shipping_address="", notes=""):
	cart, _ = Cart.objects.get_or_create(user=user)
	cart = Cart.objects.select_for_update().get(pk=cart.pk)
	items = list(cart.items.select_related("product").select_for_update())
	if not items:
		raise ValidationError({"cart": "Cart is empty."})

	order = _create_order_from_lines(
		user,
		[(item.product_id, item.size or "", item.quantity) for item in items],
		error_key="cart",
		shipping_address=shipping_address,
		notes=notes,
	)
	cart.items.all().delete()
	return order


def _merge_admin_lines(items):
	"""Validate admin-entered lines and merge duplicates of the same product + size."""
	merged = {}
	for raw in items:
		product = _get_shoppable_product(raw["product_id"])
		size = _resolve_cart_size(product, raw.get("size", ""))
		key = (product.pk, size)
		merged[key] = merged.get(key, 0) + int(raw["quantity"])
	return [(product_id, size, qty) for (product_id, size), qty in merged.items()]


@transaction.atomic
def create_admin_order(
	customer,
	items,
	*,
	placed_by,
	channel=Order.Channel.PHONE,
	shipping_address="",
	notes="",
	payment=None,
):
	"""Order entered by an admin for a customer (phone, social, walk-in...)."""
	if not items:
		raise ValidationError({"items": "Add at least one product."})
	order = _create_order_from_lines(
		customer,
		_merge_admin_lines(items),
		error_key="items",
		shipping_address=shipping_address,
		notes=notes,
		channel=channel,
		placed_by=placed_by,
	)
	if payment and payment.get("amount"):
		record_admin_payment(
			order,
			amount=payment["amount"],
			method=payment.get("method") or PaymentProof.Method.CASH,
			note=payment.get("note", ""),
			admin=placed_by,
		)
		order.refresh_from_db()
	return order


@transaction.atomic
def record_admin_payment(order, *, amount, method, admin, note=""):
	"""Payment an admin received directly; counted immediately, no review step."""
	order = Order.objects.select_for_update().get(pk=order.pk)
	if order.status == Order.Status.CANCELLED:
		raise ValidationError({"status": "Cannot record a payment on a cancelled order."})
	amount = Decimal(amount).quantize(Decimal("0.01"))
	if amount <= 0:
		raise ValidationError({"amount": "Amount must be greater than zero."})
	remaining = order.remaining_amount.quantize(Decimal("0.01"))
	if amount > remaining:
		raise ValidationError({"amount": f"Amount cannot exceed remaining balance ({remaining})."})

	if order.amount_paid <= 0 and amount >= order.total_price:
		kind = PaymentProof.PaymentKind.FULL
	elif not order.has_minimum_deposit:
		kind = PaymentProof.PaymentKind.DEPOSIT
	else:
		kind = PaymentProof.PaymentKind.REMAINING
	now = timezone.now()
	proof = PaymentProof.objects.create(
		order=order,
		uploaded_by=admin,
		amount=amount,
		kind=kind,
		method=method,
		status=PaymentProof.VerificationStatus.APPROVED,
		admin_note=note or "",
		reviewed_by=admin,
		reviewed_at=now,
	)

	order.amount_paid = (order.amount_paid + amount).quantize(Decimal("0.01"))
	update_fields = ["amount_paid", "updated_at"]
	if (
		order.status in {Order.Status.PENDING_PAYMENT, Order.Status.PAYMENT_SUBMITTED}
		and order.has_minimum_deposit
	):
		order.status = Order.Status.PAYMENT_VERIFIED
		update_fields.append("status")
	became_completed = False
	if order.is_fully_paid and order.status == Order.Status.DELIVERED:
		order.status = Order.Status.COMPLETED
		update_fields.append("status")
		became_completed = True
	order.save(update_fields=update_fields)
	if became_completed:
		_bump_sold_counts(order)

	from .queue import maybe_enter_queue_for_order, recompute_expert_queue

	for expert_id in maybe_enter_queue_for_order(order):
		recompute_expert_queue(expert_id)
	return proof


def _create_order_from_lines(
	user,
	lines,
	*,
	error_key,
	shipping_address="",
	notes="",
	channel=Order.Channel.ONLINE,
	placed_by=None,
):
	"""Price, stock-check and persist an order. ``lines`` = [(product_id, size, qty)]."""
	# Lock product rows so parallel checkouts cannot oversell the same units.
	product_ids = [product_id for product_id, _, _ in lines if product_id]
	locked = {
		p.pk: p
		for p in Product.objects.select_for_update().filter(pk__in=product_ids)
	}

	for product_id, size, quantity in lines:
		product = locked.get(product_id)
		if product is None or not product.is_active or product.status not in SHOPPABLE_STATUSES:
			name = product.name if product else f"#{product_id}"
			raise ValidationError({error_key: f"Product '{name}' is no longer available."})
		_assert_quantity_against_stock(product, quantity, size=size)

	from discounts.services import build_discount_index

	discounts = build_discount_index()
	order_items = []
	total = Decimal("0.00")
	for product_id, size, quantity in lines:
		product = locked[product_id]
		unit, discount = discounts.sale_price(product)
		line_total = (unit * quantity).quantize(Decimal("0.01"))
		total += line_total
		# ACTIVE with on-hand units = inventory-backed; OOS/zero = made-to-order.
		stock_required = (
			product.status == Product.ProductStatus.ACTIVE and product.stock_quantity > 0
		)
		order_items.append(
			OrderItem(
				order=None,  # set after create
				product=product,
				product_name=product.name,
				size=size,
				unit_price=unit,
				list_price=product.price,
				discount_percent=discount.percent if discount else Decimal("0.00"),
				discount_name=discount.name if discount else "",
				quantity=quantity,
				line_total=line_total,
				stock_required=stock_required,
			)
		)

	order = Order.objects.create(
		user=user,
		total_price=total,
		shipping_address=shipping_address or "",
		notes=(notes or "").strip(),
		channel=channel,
		placed_by=placed_by,
	)

	for oi in order_items:
		oi.order = order
	OrderItem.objects.bulk_create(order_items)
	# Reserve inventory at checkout for stock-backed lines (restored on cancel).
	_decrement_stock_for_order(order, mark_adjusted=True)
	return order


def assert_order_transition(order, new_status):
	allowed = ALLOWED_ORDER_TRANSITIONS.get(order.status, set())
	if new_status not in allowed:
		raise ValidationError(
			{
				"status": (
					f"Cannot move order from '{order.status}' to '{new_status}'."
				)
			}
		)


def assert_custom_order_transition(custom_order, new_status):
	allowed = ALLOWED_CUSTOM_ORDER_TRANSITIONS.get(custom_order.status, set())
	if new_status not in allowed:
		raise ValidationError(
			{
				"status": (
					f"Cannot move custom order from '{custom_order.status}' to '{new_status}'."
				)
			}
		)


def pending_proof_reserved(order, *, exclude_proof_id=None):
	qs = order.payment_proofs.filter(status=PaymentProof.VerificationStatus.PENDING)
	if exclude_proof_id is not None:
		qs = qs.exclude(pk=exclude_proof_id)
	total = Decimal("0.00")
	for row in qs:
		total += row.amount
	return total.quantize(Decimal("0.01"))


@transaction.atomic
def transition_order_to_in_progress(order, *, decrement_stock=True):
	"""Shared path for payment/admin/expert starts — deposit + stock once."""
	order = Order.objects.select_for_update().get(pk=order.pk)
	if not order.has_minimum_deposit:
		raise ValidationError(
			{"amount_paid": "At least 50% deposit must be paid before production."}
		)
	if order.status == Order.Status.IN_PROGRESS:
		from .queue import maybe_enter_queue_for_order, recompute_expert_queue

		for expert_id in maybe_enter_queue_for_order(order):
			recompute_expert_queue(expert_id)
		return order
	assert_order_transition(order, Order.Status.IN_PROGRESS)
	order.status = Order.Status.IN_PROGRESS
	order.save(update_fields=["status", "updated_at"])
	if decrement_stock:
		_decrement_stock_for_order(order, mark_adjusted=True)
	from .queue import maybe_enter_queue_for_order, recompute_expert_queue

	for expert_id in maybe_enter_queue_for_order(order):
		recompute_expert_queue(expert_id)
	return order


@transaction.atomic
def apply_payment_proof_decision(proof, *, approved, reviewer, admin_note=""):
	proof = PaymentProof.objects.select_for_update().select_related("order").get(pk=proof.pk)
	if proof.status != PaymentProof.VerificationStatus.PENDING:
		raise ValidationError({"status": "This payment proof was already reviewed."})

	order = Order.objects.select_for_update().get(pk=proof.order_id)
	proof.reviewed_by = reviewer
	proof.reviewed_at = timezone.now()
	proof.admin_note = admin_note or ""

	if approved:
		proof.status = PaymentProof.VerificationStatus.APPROVED
		proof.save(update_fields=["status", "reviewed_by", "reviewed_at", "admin_note"])

		room = (order.remaining_amount).quantize(Decimal("0.01"))
		applied = proof.amount if proof.amount <= room else room
		order.amount_paid = (order.amount_paid + applied).quantize(Decimal("0.01"))
		update_fields = ["amount_paid", "updated_at"]

		if order.status == Order.Status.PAYMENT_SUBMITTED:
			assert_order_transition(order, Order.Status.PAYMENT_VERIFIED)
			order.status = Order.Status.PAYMENT_VERIFIED
			update_fields.append("status")

		# Stay payment_verified after deposit; in_progress starts when a line begins.
		became_completed = False
		if order.is_fully_paid and order.status == Order.Status.DELIVERED:
			assert_order_transition(order, Order.Status.COMPLETED)
			order.status = Order.Status.COMPLETED
			update_fields.append("status")
			became_completed = True

		order.save(update_fields=list(dict.fromkeys(update_fields)))
		if became_completed:
			_bump_sold_counts(order)

		# Deposit may unlock queue membership for already-assigned lines.
		from .queue import maybe_enter_queue_for_order, recompute_expert_queue

		for expert_id in maybe_enter_queue_for_order(order):
			recompute_expert_queue(expert_id)
	else:
		proof.status = PaymentProof.VerificationStatus.REJECTED
		proof.save(update_fields=["status", "reviewed_by", "reviewed_at", "admin_note"])
		other_pending = order.payment_proofs.filter(
			status=PaymentProof.VerificationStatus.PENDING
		).exclude(pk=proof.pk).exists()
		if order.status == Order.Status.PAYMENT_SUBMITTED and not other_pending:
			order.status = Order.Status.PENDING_PAYMENT
			order.save(update_fields=["status", "updated_at"])

	return proof


@transaction.atomic
def mark_order_delivered(order):
	order = Order.objects.select_for_update().get(pk=order.pk)
	if order.status == Order.Status.COMPLETED:
		return order
	if order.status == Order.Status.DELIVERED:
		if order.is_fully_paid:
			assert_order_transition(order, Order.Status.COMPLETED)
			order.status = Order.Status.COMPLETED
			order.save(update_fields=["status", "updated_at"])
			_bump_sold_counts(order)
		return order
	assert_order_transition(order, Order.Status.DELIVERED)
	order.status = Order.Status.DELIVERED
	order.save(update_fields=["status", "updated_at"])
	# Close any open item production clocks when admin marks delivered.
	now = timezone.now()
	for item in order.items.select_for_update().all():
		if item.expert_started_at and item.expert_completed_at is None:
			item.expert_completed_at = now
			item.save(update_fields=["expert_completed_at"])
	if order.is_fully_paid:
		assert_order_transition(order, Order.Status.COMPLETED)
		order.status = Order.Status.COMPLETED
		order.save(update_fields=["status", "updated_at"])
		_bump_sold_counts(order)
	return order


def _bump_sold_counts(order):
	from django.db.models import F

	for item in order.items.select_related("product"):
		if item.product_id:
			Product.objects.filter(pk=item.product_id).update(
				sold_count=F("sold_count") + item.quantity
			)


def _decrement_stock_for_order(order, *, mark_adjusted=False):
	"""Reduce stock for inventory-backed lines; made-to-order lines stay untouched."""
	if getattr(order, "stock_adjusted", False):
		return

	adjusted_any = False
	for item in order.items.select_related("product"):
		if not item.product_id:
			continue
		# Legacy rows (pre stock_required): treat positive on-hand as inventory-backed.
		requires = bool(getattr(item, "stock_required", False))
		product = Product.objects.select_for_update().get(pk=item.product_id)
		if not requires:
			# Made-to-order / OOS at checkout — never invent a failure or phantom take.
			continue
		if product.stock_quantity < item.quantity:
			raise ValidationError(
				{"stock": f"Insufficient stock for '{product.name}'."}
			)
		product.stock_quantity -= item.quantity
		product.sync_stock_status()
		product.save(update_fields=["stock_quantity", "status", "updated_at"])
		# Prefer the ordered size; fall back to pool heuristic for legacy lines.
		_decrement_variant_for_item(product, item.quantity, size=getattr(item, "size", "") or "")
		item.stock_taken = item.quantity
		item.save(update_fields=["stock_taken"])
		adjusted_any = True

	if mark_adjusted and adjusted_any:
		Order.objects.filter(pk=order.pk).update(stock_adjusted=True)
		order.stock_adjusted = True
	elif mark_adjusted and not adjusted_any:
		# Pure MTO carts: mark adjusted so we don't re-attempt later.
		Order.objects.filter(pk=order.pk).update(stock_adjusted=True)
		order.stock_adjusted = True


def _decrement_variant_for_item(product, quantity, *, size=""):
	"""Decrement the named size variant, or spread across the pool if size unknown."""
	from products.models import ProductSizeVariant

	size = _normalize_size(size)
	if size:
		variant = (
			ProductSizeVariant.objects.select_for_update()
			.filter(product=product, size=size)
			.first()
		)
		if variant is not None:
			if variant.stock_quantity < quantity:
				raise ValidationError(
					{
						"stock": (
							f"Insufficient stock for '{product.name}' ({size})."
						)
					}
				)
			variant.stock_quantity -= quantity
			variant.save(update_fields=["stock_quantity"])
			return

	variants = list(
		ProductSizeVariant.objects.select_for_update()
		.filter(product=product, stock_quantity__gt=0)
		.order_by("-stock_quantity", "size")
	)
	if not variants:
		return
	remaining = quantity
	for variant in variants:
		if remaining <= 0:
			break
		take = min(variant.stock_quantity, remaining)
		variant.stock_quantity -= take
		variant.save(update_fields=["stock_quantity"])
		remaining -= take


def _restore_variant_for_item(product, quantity, *, size=""):
	"""Restore units onto the named size variant, or the first variant if unknown."""
	from products.models import ProductSizeVariant

	size = _normalize_size(size)
	variant = None
	if size:
		variant = (
			ProductSizeVariant.objects.select_for_update()
			.filter(product=product, size=size)
			.first()
		)
	if variant is None:
		variant = (
			ProductSizeVariant.objects.select_for_update()
			.filter(product=product)
			.order_by("size")
			.first()
		)
	if not variant:
		return
	variant.stock_quantity += quantity
	variant.save(update_fields=["stock_quantity"])


def _restore_stock_for_order(order):
	"""Return inventory taken for this order (cancel-from-production)."""
	if not getattr(order, "stock_adjusted", False):
		return

	for item in order.items.select_related("product"):
		taken = int(item.stock_taken or 0)
		if taken <= 0 or not item.product_id:
			continue
		product = Product.objects.select_for_update().get(pk=item.product_id)
		product.stock_quantity += taken
		product.sync_stock_status()
		product.save(update_fields=["stock_quantity", "status", "updated_at"])
		_restore_variant_for_item(product, taken, size=getattr(item, "size", "") or "")
		item.stock_taken = 0
		item.save(update_fields=["stock_taken"])

	Order.objects.filter(pk=order.pk).update(stock_adjusted=False)
	order.stock_adjusted = False


@transaction.atomic
def cancel_order(order):
	"""Cancel an open order and restore inventory when production had reserved it."""
	from .queue import leave_all_item_queues_for_order, recompute_expert_queue

	order = Order.objects.select_for_update().get(pk=order.pk)
	assert_order_transition(order, Order.Status.CANCELLED)
	_restore_stock_for_order(order)
	order.status = Order.Status.CANCELLED
	order.save(update_fields=["status", "updated_at"])
	for item in order.items.select_for_update().all():
		item.expert_started_at = None
		item.expert_completed_at = None
		item.production_days_override = None
		item.estimated_completion_days = None
		item.queue_entered_at = None
		item.queue_position = None
		item.estimated_ready_at = None
		item.save(
			update_fields=[
				"expert_started_at",
				"expert_completed_at",
				"production_days_override",
				"estimated_completion_days",
				"queue_entered_at",
				"queue_position",
				"estimated_ready_at",
			]
		)
	expert_ids = leave_all_item_queues_for_order(order)
	for expert_id in expert_ids:
		recompute_expert_queue(expert_id)
	return order


@transaction.atomic
def complete_order_if_paid(order):
	order = Order.objects.select_for_update().get(pk=order.pk)
	if order.status == Order.Status.COMPLETED:
		return order
	if order.status != Order.Status.DELIVERED:
		raise ValidationError({"status": "Order must be delivered before completion."})
	if not order.is_fully_paid:
		raise ValidationError(
			{"amount_paid": "Order must be fully paid before completion."}
		)
	assert_order_transition(order, Order.Status.COMPLETED)
	order.status = Order.Status.COMPLETED
	order.save(update_fields=["status", "updated_at"])
	_bump_sold_counts(order)
	# Stock already reserved at checkout for inventory-backed lines.
	return order


def custom_order_deposit_ok(custom_order: CustomOrder) -> bool:
	return custom_order.has_minimum_deposit
