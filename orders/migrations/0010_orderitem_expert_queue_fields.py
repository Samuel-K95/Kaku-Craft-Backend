from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def copy_order_expert_to_items(apps, schema_editor):
	Order = apps.get_model("orders", "Order")
	OrderItem = apps.get_model("orders", "OrderItem")
	for order in Order.objects.all().iterator():
		if not order.assigned_expert_id and not order.expert_started_at and not order.queue_entered_at:
			continue
		OrderItem.objects.filter(order_id=order.pk).update(
			assigned_expert_id=order.assigned_expert_id,
			assigned_at=order.assigned_at,
			queue_entered_at=order.queue_entered_at,
			production_days_base=order.production_days_base,
			production_days_override=order.production_days_override,
			estimated_ready_at=order.estimated_ready_at,
			queue_position=order.queue_position,
			estimated_completion_days=order.estimated_completion_days,
			expert_started_at=order.expert_started_at,
			expert_completed_at=order.expert_completed_at,
		)


def noop_reverse(apps, schema_editor):
	pass


class Migration(migrations.Migration):

	dependencies = [
		migrations.swappable_dependency(settings.AUTH_USER_MODEL),
		("orders", "0009_cartitem_orderitem_size"),
	]

	operations = [
		migrations.AddField(
			model_name="orderitem",
			name="assigned_expert",
			field=models.ForeignKey(
				blank=True,
				null=True,
				on_delete=django.db.models.deletion.SET_NULL,
				related_name="assigned_order_items",
				to=settings.AUTH_USER_MODEL,
			),
		),
		migrations.AddField(
			model_name="orderitem",
			name="assigned_at",
			field=models.DateTimeField(blank=True, null=True),
		),
		migrations.AddField(
			model_name="orderitem",
			name="queue_entered_at",
			field=models.DateTimeField(blank=True, null=True),
		),
		migrations.AddField(
			model_name="orderitem",
			name="production_days_base",
			field=models.PositiveIntegerField(blank=True, null=True),
		),
		migrations.AddField(
			model_name="orderitem",
			name="production_days_override",
			field=models.PositiveIntegerField(blank=True, null=True),
		),
		migrations.AddField(
			model_name="orderitem",
			name="estimated_ready_at",
			field=models.DateField(blank=True, null=True),
		),
		migrations.AddField(
			model_name="orderitem",
			name="queue_position",
			field=models.PositiveIntegerField(blank=True, null=True),
		),
		migrations.AddField(
			model_name="orderitem",
			name="estimated_completion_days",
			field=models.PositiveIntegerField(blank=True, null=True),
		),
		migrations.AddField(
			model_name="orderitem",
			name="expert_started_at",
			field=models.DateTimeField(blank=True, null=True),
		),
		migrations.AddField(
			model_name="orderitem",
			name="expert_completed_at",
			field=models.DateTimeField(blank=True, null=True),
		),
		migrations.AddIndex(
			model_name="orderitem",
			index=models.Index(
				fields=["assigned_expert", "queue_entered_at"],
				name="orders_orde_assigne_item_qent_idx",
			),
		),
		migrations.AddIndex(
			model_name="orderitem",
			index=models.Index(
				fields=["assigned_expert", "queue_position"],
				name="orders_orde_assigne_item_qpos_idx",
			),
		),
		migrations.RunPython(copy_order_expert_to_items, noop_reverse),
		migrations.RemoveIndex(
			model_name="order",
			name="orders_orde_assigne_19a5e5_idx",
		),
		migrations.RemoveIndex(
			model_name="order",
			name="orders_orde_assigne_539179_idx",
		),
		migrations.RemoveField(model_name="order", name="assigned_expert"),
		migrations.RemoveField(model_name="order", name="assigned_at"),
		migrations.RemoveField(model_name="order", name="queue_entered_at"),
		migrations.RemoveField(model_name="order", name="production_days_base"),
		migrations.RemoveField(model_name="order", name="production_days_override"),
		migrations.RemoveField(model_name="order", name="estimated_ready_at"),
		migrations.RemoveField(model_name="order", name="queue_position"),
		migrations.RemoveField(model_name="order", name="estimated_completion_days"),
		migrations.RemoveField(model_name="order", name="expert_started_at"),
		migrations.RemoveField(model_name="order", name="expert_completed_at"),
	]
