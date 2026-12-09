"""Per-expert FIFO production queue and ETA recompute."""

from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import Order

DEFAULT_PRODUCTION_DAYS = 14

FINISHED_STATUSES = {
	Order.Status.DELIVERED,
	Order.Status.COMPLETED,
	Order.Status.CANCELLED,
}


def order_base_production_days(order) -> int:
	"""Max product production_days across lines; fallback DEFAULT_PRODUCTION_DAYS."""
	days = 0
	items = order.items.select_related("product").all()
	for item in items:
		if item.product_id and item.product is not None:
			days = max(days, int(item.product.production_days or 0))
	return days if days > 0 else DEFAULT_PRODUCTION_DAYS


def is_deposit_ready(order) -> bool:
	"""Queue membership requires the real 50% deposit, not status alone."""
	return bool(order.has_minimum_deposit)


def is_open_queue_job(order) -> bool:
	if order.assigned_expert_id is None:
		return False
	if order.expert_completed_at is not None:
		return False
	if order.status in FINISHED_STATUSES:
		return False
	if order.queue_entered_at is None:
		return False
	return True


def clear_queue_fields(order, *, save=True):
	order.queue_position = None
	order.estimated_ready_at = None
	# Keep base/override history; only clear join if leaving expert entirely.
	if save:
		order.save(
			update_fields=["queue_position", "estimated_ready_at", "updated_at"]
		)


@transaction.atomic
def maybe_enter_queue(order) -> bool:
	"""
	Join FIFO when assigned + deposit-ready and not yet queued.
	Returns True if the order entered (or was already in) the queue and should recompute.
	"""
	order = Order.objects.select_for_update().prefetch_related("items__product").get(pk=order.pk)
	if order.assigned_expert_id is None:
		return False
	if order.status in FINISHED_STATUSES or order.expert_completed_at is not None:
		return False
	if not is_deposit_ready(order):
		return False
	if order.queue_entered_at is not None:
		return True

	order.queue_entered_at = timezone.now()
	if order.production_days_base is None:
		order.production_days_base = order_base_production_days(order)
	order.save(
		update_fields=["queue_entered_at", "production_days_base", "updated_at"]
	)
	return True


@transaction.atomic
def leave_expert_queue(order):
	"""Clear queue membership fields when unassigned or finished."""
	order = Order.objects.select_for_update().get(pk=order.pk)
	order.queue_entered_at = None
	order.queue_position = None
	order.estimated_ready_at = None
	order.save(
		update_fields=[
			"queue_entered_at",
			"queue_position",
			"estimated_ready_at",
			"updated_at",
		]
	)


def _open_queue_queryset(expert_id):
	return (
		Order.objects.filter(assigned_expert_id=expert_id)
		.filter(expert_completed_at__isnull=True)
		.exclude(status__in=FINISHED_STATUSES)
		.filter(queue_entered_at__isnull=False)
		.order_by("queue_entered_at", "id")
	)


@transaction.atomic
def recompute_expert_queue(expert_id) -> int:
	"""
	Recompute queue_position + estimated_ready_at for an expert's open jobs.
	Returns number of open jobs updated.
	"""
	if expert_id is None:
		return 0

	jobs = list(_open_queue_queryset(expert_id).select_for_update())
	if not jobs:
		return 0

	today = timezone.localdate()
	cursor = today
	for index, job in enumerate(jobs, start=1):
		duration = int(job.effective_production_days or DEFAULT_PRODUCTION_DAYS)
		if index == 1 and job.expert_started_at:
			started = timezone.localtime(job.expert_started_at).date()
			# Overdue head: ready-at is max(planned end, today), not today+full duration.
			cursor = max(started + timedelta(days=duration), today)
		else:
			cursor = cursor + timedelta(days=duration)
		job.queue_position = index
		job.estimated_ready_at = cursor
		# Legacy field: calendar days remaining (may be 0 when due today).
		job.estimated_completion_days = max(0, (cursor - today).days)
		job.save(
			update_fields=[
				"queue_position",
				"estimated_ready_at",
				"estimated_completion_days",
				"updated_at",
			]
		)

	# Clear stale positions on finished/non-queued assigned orders.
	Order.objects.filter(assigned_expert_id=expert_id).filter(
		Q(expert_completed_at__isnull=False) | Q(status__in=FINISHED_STATUSES) | Q(queue_entered_at__isnull=True)
	).exclude(queue_position__isnull=True, estimated_ready_at__isnull=True).update(
		queue_position=None,
		estimated_ready_at=None,
	)
	return len(jobs)


def recompute_all_queues() -> int:
	expert_ids = (
		Order.objects.filter(assigned_expert_id__isnull=False, queue_entered_at__isnull=False)
		.exclude(status__in=FINISHED_STATUSES)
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
