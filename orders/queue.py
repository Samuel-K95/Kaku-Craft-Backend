"""Per-expert FIFO production queue on OrderItem lines."""

from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import Order, OrderItem

DEFAULT_PRODUCTION_DAYS = 14

FINISHED_ORDER_STATUSES = {
	Order.Status.DELIVERED,
	Order.Status.COMPLETED,
	Order.Status.CANCELLED,
}


def item_base_production_days(item) -> int:
	if item.product_id and getattr(item, "product", None) is not None:
		days = int(item.product.production_days or 0)
		if days > 0:
			return days
	return DEFAULT_PRODUCTION_DAYS


def is_deposit_ready(order) -> bool:
	return bool(order.has_minimum_deposit)


def is_open_queue_job(item) -> bool:
	if item.assigned_expert_id is None:
		return False
	if item.expert_completed_at is not None:
		return False
	if item.order.status in FINISHED_ORDER_STATUSES:
		return False
	if item.queue_entered_at is None:
		return False
	return True


def clear_queue_fields(item, *, save=True):
	item.queue_position = None
	item.estimated_ready_at = None
	if save:
		item.save(update_fields=["queue_position", "estimated_ready_at"])


@transaction.atomic
def maybe_enter_queue(item) -> bool:
	"""
	Join FIFO when line has expert + parent deposit-ready and not yet queued.
	Returns True if the item entered (or was already in) the queue.
	"""
	# Lock only OrderItem — nullable product FK must not appear in FOR UPDATE joins.
	item = OrderItem.objects.select_for_update().select_related("order").get(pk=item.pk)
	order = item.order
	if item.assigned_expert_id is None:
		return False
	if order.status in FINISHED_ORDER_STATUSES or item.expert_completed_at is not None:
		return False
	if not is_deposit_ready(order):
		return False
	if item.queue_entered_at is not None:
		return True

	item.queue_entered_at = timezone.now()
	if item.production_days_base is None:
		if item.product_id and getattr(item, "product", None) is None:
			from products.models import Product

			item.product = Product.objects.filter(pk=item.product_id).first()
		item.production_days_base = item_base_production_days(item)
	item.save(update_fields=["queue_entered_at", "production_days_base"])
	return True


@transaction.atomic
def maybe_enter_queue_for_order(order) -> list[int]:
	"""Unlock queue for every assigned line on an order once deposit is ready."""
	order = Order.objects.select_for_update().get(pk=order.pk)
	expert_ids = []
	for item in order.items.all():
		if maybe_enter_queue(item) and item.assigned_expert_id:
			expert_ids.append(item.assigned_expert_id)
	return list(dict.fromkeys(expert_ids))


@transaction.atomic
def leave_expert_queue(item):
	"""Clear queue membership fields when unassigned or finished."""
	item = OrderItem.objects.select_for_update().get(pk=item.pk)
	item.queue_entered_at = None
	item.queue_position = None
	item.estimated_ready_at = None
	item.save(
		update_fields=[
			"queue_entered_at",
			"queue_position",
			"estimated_ready_at",
		]
	)


@transaction.atomic
def leave_all_item_queues_for_order(order) -> list[int]:
	"""Clear queue for every line on cancel / admin finish."""
	order = Order.objects.select_for_update().get(pk=order.pk)
	expert_ids = []
	for item in order.items.select_for_update().all():
		if item.assigned_expert_id:
			expert_ids.append(item.assigned_expert_id)
		item.queue_entered_at = None
		item.queue_position = None
		item.estimated_ready_at = None
		item.save(
			update_fields=[
				"queue_entered_at",
				"queue_position",
				"estimated_ready_at",
			]
		)
	return list(dict.fromkeys(expert_ids))


def _open_queue_queryset(expert_id):
	return (
		OrderItem.objects.filter(assigned_expert_id=expert_id)
		.filter(expert_completed_at__isnull=True)
		.exclude(order__status__in=FINISHED_ORDER_STATUSES)
		.filter(queue_entered_at__isnull=False)
		.select_related("order", "product")
		.order_by("queue_entered_at", "id")
	)


@transaction.atomic
def recompute_expert_queue(expert_id) -> int:
	"""
	Recompute queue_position + estimated_ready_at for an expert's open item jobs.
	Returns number of open jobs updated.
	"""
	if expert_id is None:
		return 0

	# of=("self",) avoids FOR UPDATE on nullable product outer join (Postgres).
	jobs = list(_open_queue_queryset(expert_id).select_for_update(of=("self",)))
	if not jobs:
		OrderItem.objects.filter(assigned_expert_id=expert_id).filter(
			Q(expert_completed_at__isnull=False)
			| Q(order__status__in=FINISHED_ORDER_STATUSES)
			| Q(queue_entered_at__isnull=True)
		).exclude(queue_position__isnull=True, estimated_ready_at__isnull=True).update(
			queue_position=None,
			estimated_ready_at=None,
		)
		return 0

	today = timezone.localdate()
	cursor = today
	for index, job in enumerate(jobs, start=1):
		duration = int(job.effective_production_days or DEFAULT_PRODUCTION_DAYS)
		if index == 1 and job.expert_started_at:
			started = timezone.localtime(job.expert_started_at).date()
			cursor = max(started + timedelta(days=duration), today)
		else:
			cursor = cursor + timedelta(days=duration)
		job.queue_position = index
		job.estimated_ready_at = cursor
		job.estimated_completion_days = max(0, (cursor - today).days)
		job.save(
			update_fields=[
				"queue_position",
				"estimated_ready_at",
				"estimated_completion_days",
			]
		)

	OrderItem.objects.filter(assigned_expert_id=expert_id).filter(
		Q(expert_completed_at__isnull=False)
		| Q(order__status__in=FINISHED_ORDER_STATUSES)
		| Q(queue_entered_at__isnull=True)
	).exclude(queue_position__isnull=True, estimated_ready_at__isnull=True).update(
		queue_position=None,
		estimated_ready_at=None,
	)
	return len(jobs)


def recompute_all_queues() -> int:
	expert_ids = (
		OrderItem.objects.filter(
			assigned_expert_id__isnull=False, queue_entered_at__isnull=False
		)
		.exclude(order__status__in=FINISHED_ORDER_STATUSES)
		.filter(expert_completed_at__isnull=True)
		.values_list("assigned_expert_id", flat=True)
		.distinct()
	)
	total = 0
	for expert_id in expert_ids:
		total += recompute_expert_queue(expert_id)
	return total


def expert_workload_summary(expert_id) -> dict:
	jobs = list(_open_queue_queryset(expert_id))
	projected_clear = None
	for job in jobs:
		if job.estimated_ready_at and (
			projected_clear is None or job.estimated_ready_at > projected_clear
		):
			projected_clear = job.estimated_ready_at
	return {
		"expert_id": expert_id,
		"open_jobs": len(jobs),
		"projected_clear_date": projected_clear.isoformat() if projected_clear else None,
		"total_production_days": sum(int(j.effective_production_days or 0) for j in jobs),
	}


def experts_workload() -> list:
	from django.contrib.auth import get_user_model

	User = get_user_model()
	experts = User.objects.filter(role=User.Role.EXPERT, is_active=True).order_by("full_name")
	payload = []
	for expert in experts:
		summary = expert_workload_summary(expert.id)
		summary["expert_name"] = expert.full_name
		summary["expert_email"] = expert.email
		payload.append(summary)
	return payload
