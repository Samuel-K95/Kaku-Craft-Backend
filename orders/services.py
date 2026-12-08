from decimal import Decimal

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from products.models import Product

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


def _assert_quantity_against_stock(product, quantity):
	"""In-stock items cannot exceed available units; OOS is made-to-order."""
	if product.status == Product.ProductStatus.OUT_OF_STOCK or product.stock_quantity <= 0:
		return
	if quantity > product.stock_quantity:
		raise ValidationError(
			{
				"quantity": (
					f"Only {product.stock_quantity} unit(s) of '{product.name}' available."
				)
			}
		)


def add_to_cart(user, product_id, quantity=1):
	if quantity < 1:
		raise ValidationError({"quantity": "Quantity must be at least 1."})

	product = _get_shoppable_product(product_id)
	cart = get_or_create_cart(user)
	item, created = CartItem.objects.get_or_create(
		cart=cart,
		product=product,
		defaults={"quantity": quantity},
	)
	new_qty = quantity if created else item.quantity + quantity
	_assert_quantity_against_stock(product, new_qty)
	if not created:
		item.quantity = new_qty
		item.save(update_fields=["quantity", "updated_at"])
	return item


@transaction.atomic
def create_order_from_cart(user, *, shipping_address="", notes="", discount_code=""):
	cart = get_or_create_cart(user)
	items = list(cart.items.select_related("product"))
	if not items:
		raise ValidationError({"cart": "Cart is empty."})

	for item in items:
		product = item.product
		if not product.is_active or product.status not in SHOPPABLE_STATUSES:
			raise ValidationError(
				{"cart": f"Product '{product.name}' is no longer available."}
			)
		_assert_quantity_against_stock(product, item.quantity)

	discount = None
	if discount_code:
		from discounts.services import compute_line_discount, get_active_discount

		discount = get_active_discount(discount_code)

	order_items = []
	total = Decimal("0.00")
	for item in items:
		unit = item.product.price
		if discount:
			unit = (unit - compute_line_discount(discount, unit, item.product_id)).quantize(
				Decimal("0.01")
			)
		line_total = (unit * item.quantity).quantize(Decimal("0.01"))
		total += line_total
		order_items.append(
			OrderItem(
				order=None,  # set after create
				product=item.product,
				product_name=item.product.name,
				unit_price=unit,
				quantity=item.quantity,
				line_total=line_total,
			)
		)

	note_bits = [notes or ""]
	if discount:
		note_bits.append(f"Discount applied: {discount.code}")
	# 100% discount / free order: skip payment gate and start production.
	initial_status = Order.Status.PENDING_PAYMENT
	initial_paid = Decimal("0.00")
	if total <= 0:
		initial_status = Order.Status.IN_PROGRESS
		initial_paid = Decimal("0.00")

	order = Order.objects.create(
		user=user,
		total_price=total,
		amount_paid=initial_paid,
		shipping_address=shipping_address or "",
		notes="\n".join(b for b in note_bits if b).strip(),
		status=initial_status,
	)

	for oi in order_items:
		oi.order = order
	OrderItem.objects.bulk_create(order_items)
	cart.items.all().delete()
	if total <= 0:
		_decrement_stock_for_order(order)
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
	if not order.has_minimum_deposit:
		raise ValidationError(
			{"amount_paid": "At least 50% deposit must be paid before production."}
		)
	if order.status == Order.Status.IN_PROGRESS:
		from .queue import maybe_enter_queue, recompute_expert_queue

		if maybe_enter_queue(order) and order.assigned_expert_id:
			recompute_expert_queue(order.assigned_expert_id)
		return order
	assert_order_transition(order, Order.Status.IN_PROGRESS)
	order.status = Order.Status.IN_PROGRESS
	order.save(update_fields=["status", "updated_at"])
	if decrement_stock:
		_decrement_stock_for_order(order)
	from .queue import maybe_enter_queue, recompute_expert_queue

	if maybe_enter_queue(order) and order.assigned_expert_id:
		recompute_expert_queue(order.assigned_expert_id)
	return order


@transaction.atomic
def apply_payment_proof_decision(proof, *, approved, reviewer, admin_note=""):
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

		stock_should_decrement = False
		if order.has_minimum_deposit and order.status == Order.Status.PAYMENT_VERIFIED:
			assert_order_transition(order, Order.Status.IN_PROGRESS)
			order.status = Order.Status.IN_PROGRESS
			update_fields.append("status")
			stock_should_decrement = True

		if order.is_fully_paid and order.status == Order.Status.DELIVERED:
			assert_order_transition(order, Order.Status.COMPLETED)
			order.status = Order.Status.COMPLETED
			update_fields.append("status")

		order.save(update_fields=list(dict.fromkeys(update_fields)))
		if stock_should_decrement:
			_decrement_stock_for_order(order)

		# Deposit may unlock queue membership for an already-assigned expert.
		from .queue import maybe_enter_queue, recompute_expert_queue

		if maybe_enter_queue(order) and order.assigned_expert_id:
			recompute_expert_queue(order.assigned_expert_id)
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
	assert_order_transition(order, Order.Status.DELIVERED)
	order.status = Order.Status.DELIVERED
	order.save(update_fields=["status", "updated_at"])
	if order.is_fully_paid:
		assert_order_transition(order, Order.Status.COMPLETED)
		order.status = Order.Status.COMPLETED
		order.save(update_fields=["status", "updated_at"])
	return order


def _bump_sold_counts(order):
	from django.db.models import F

	for item in order.items.select_related("product"):
		if item.product_id:
			Product.objects.filter(pk=item.product_id).update(
				sold_count=F("sold_count") + item.quantity
			)


def _decrement_stock_for_order(order):
	"""Reduce stock for in-stock lines; OOS/pre-order lines stay at 0."""
	from django.db.models import F

	for item in order.items.select_related("product"):
		if not item.product_id:
			continue
		product = item.product
		if product.stock_quantity <= 0:
			continue
		Product.objects.filter(pk=product.pk, stock_quantity__gte=item.quantity).update(
			stock_quantity=F("stock_quantity") - item.quantity
		)
		fresh = Product.objects.filter(pk=product.pk).first()
		if fresh:
			fresh.sync_stock_status()
			fresh.save(update_fields=["status", "updated_at"])


@transaction.atomic
def complete_order_if_paid(order):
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
	# Stock already decremented when the order entered in_progress after deposit.
	return order


def custom_order_deposit_ok(custom_order: CustomOrder) -> bool:
	return custom_order.has_minimum_deposit
