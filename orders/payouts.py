"""Expert pay per order line: fee set at assignment, marked paid once the piece is finished."""

from collections import defaultdict
from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Order, OrderItem

FINISHED_ORDER_STATUSES = (Order.Status.DELIVERED, Order.Status.COMPLETED)
PAYOUT_STATUSES = tuple(OrderItem.PayoutStatus.values)

_finished = Q(expert_completed_at__isnull=False) | Q(order__status__in=FINISHED_ORDER_STATUSES)
STATUS_FILTERS = {
	"paid": Q(expert_paid_at__isnull=False),
	"unset": Q(expert_paid_at__isnull=True, expert_fee__isnull=True),
	"due": Q(expert_paid_at__isnull=True, expert_fee__isnull=False) & _finished,
	"pending": Q(expert_paid_at__isnull=True, expert_fee__isnull=False) & ~_finished,
}


def payout_queryset(expert_id=None):
	"""Assigned lines; cancelled orders drop out unless the expert was already paid."""
	qs = (
		OrderItem.objects.select_related("order", "assigned_expert", "expert_paid_by")
		.filter(assigned_expert__isnull=False)
		.exclude(Q(order__status=Order.Status.CANCELLED) & Q(expert_paid_at__isnull=True))
	)
	if expert_id:
		qs = qs.filter(assigned_expert_id=expert_id)
	return qs


def filter_by_status(qs, status):
	if not status:
		return qs
	if status not in STATUS_FILTERS:
		raise ValidationError({"status": f"Must be one of: {', '.join(PAYOUT_STATUSES)}."})
	return qs.filter(STATUS_FILTERS[status])


def _empty_totals():
	return {"due_total": Decimal("0"), "due_count": 0, "paid_total": Decimal("0"), "paid_count": 0,
		"pending_total": Decimal("0"), "pending_count": 0, "unset_count": 0}


def _add(totals, item):
	status = item.expert_payout_status
	fee = item.expert_fee or Decimal("0")
	if status == OrderItem.PayoutStatus.UNSET:
		totals["unset_count"] += 1
		return
	totals[f"{status}_total"] += fee
	totals[f"{status}_count"] += 1


def summarize(items):
	"""Overall totals plus one row per expert."""
	overall = _empty_totals()
	per_expert = defaultdict(_empty_totals)
	names = {}
	for item in items:
		_add(overall, item)
		_add(per_expert[item.assigned_expert_id], item)
		names[item.assigned_expert_id] = item.assigned_expert.full_name if item.assigned_expert else ""
	rows = sorted(per_expert.items(), key=lambda kv: (-kv[1]["due_total"], names[kv[0]]))
	experts = [
		{"expert_id": expert_id, "expert_name": names[expert_id], **_money_strings(totals)}
		for expert_id, totals in rows
	]
	return _money_strings(overall), experts


def _money_strings(totals):
	return {
		key: f"{value.quantize(Decimal('0.01'))}" if isinstance(value, Decimal) else value
		for key, value in totals.items()
	}


def set_expert_fee(item, fee):
	if item.expert_paid_at:
		raise ValidationError({"expert_fee": "This line is already paid. Mark it unpaid to change the fee."})
	item.expert_fee = fee
	item.save(update_fields=["expert_fee"])
	return item


def mark_paid(item_ids, *, admin, method, note=""):
	with transaction.atomic():
		items = list(
			OrderItem.objects.select_for_update()
			.select_related("order", "assigned_expert")
			.filter(pk__in=set(item_ids))
		)
		if len(items) != len(set(item_ids)):
			raise ValidationError({"item_ids": "Some lines were not found."})
		problems = []
		for item in items:
			label = f"{item.product_name} (order #{item.order_id})"
			status = item.expert_payout_status
			if item.assigned_expert_id is None:
				problems.append(f"{label} has no expert.")
			elif status == OrderItem.PayoutStatus.PAID:
				problems.append(f"{label} is already paid.")
			elif status == OrderItem.PayoutStatus.UNSET:
				problems.append(f"{label} has no fee set.")
			elif status != OrderItem.PayoutStatus.DUE:
				problems.append(f"{label} isn't finished yet.")
		if problems:
			raise ValidationError({"item_ids": problems})
		now = timezone.now()
		for item in items:
			item.expert_paid_at = now
			item.expert_paid_by = admin
			item.expert_payment_method = method
			item.expert_payment_note = note
		OrderItem.objects.bulk_update(
			items,
			["expert_paid_at", "expert_paid_by", "expert_payment_method", "expert_payment_note"],
		)
	_notify_experts(items)
	return items


def mark_unpaid(item_ids):
	with transaction.atomic():
		updated = OrderItem.objects.filter(pk__in=set(item_ids), expert_paid_at__isnull=False).update(
			expert_paid_at=None,
			expert_paid_by=None,
			expert_payment_method="",
			expert_payment_note="",
		)
	if not updated:
		raise ValidationError({"item_ids": "None of these lines are marked paid."})
	return updated


def _notify_experts(items):
	try:
		from notifications.models import Notification
	except ImportError:
		return
	by_expert = defaultdict(list)
	for item in items:
		by_expert[item.assigned_expert].append(item)
	for expert, lines in by_expert.items():
		total = sum((line.expert_fee or Decimal("0")) for line in lines)
		count = len(lines)
		try:
			Notification.objects.create(
				user=expert,
				event="expert_paid",
				title="Payment sent",
				body=f"You were paid {total:,.2f} ETB for {count} piece{'s' if count != 1 else ''}.",
				payload={"item_ids": [line.id for line in lines]},
			)
		except Exception:
			# Notifications are best-effort; a payout must not fail because of them.
			pass
