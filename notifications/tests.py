from decimal import Decimal
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from notifications.models import Notification, TelegramLink
from notifications.services import dispatch_event, ensure_telegram_link
from orders.models import Order, OrderItem
from products.models import Category, Product

User = get_user_model()


@pytest.fixture
def api_client():
	return APIClient()


@pytest.fixture
def customer(db):
	return User.objects.create_user(
		email="notify@example.com",
		full_name="Notify User",
		password="StrongPass!234",
		role=User.Role.CUSTOMER,
	)


@pytest.mark.django_db
def test_notification_list_and_telegram_link(api_client, customer):
	dispatch_event("order_placed", user=customer, order=type("O", (), {"pk": 1, "status": "pending_payment"})())
	api_client.force_authenticate(user=customer)

	listed = api_client.get(reverse("notifications:notification-list"))
	assert listed.status_code == status.HTTP_200_OK
	assert len(listed.data) == 1

	link = api_client.get(reverse("notifications:telegram-link"))
	assert link.status_code == status.HTTP_200_OK
	assert link.data["link_token"]
	assert "bot_username" in link.data
	assert "deep_link" in link.data

	token = ensure_telegram_link(customer).link_token
	with override_settings(TELEGRAM_WEBHOOK_SECRET="test-webhook-secret"):
		webhook = APIClient().post(
			reverse("notifications:telegram-webhook"),
			{"message": {"text": f"/start {token}", "chat": {"id": 12345}}},
			format="json",
			HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN="test-webhook-secret",
		)
	assert webhook.status_code == status.HTTP_200_OK
	assert webhook.data["ok"] is True
	assert webhook.data["linked_user"] == customer.id

	with override_settings(TELEGRAM_WEBHOOK_SECRET="test-webhook-secret"):
		ignored = APIClient().post(
			reverse("notifications:telegram-webhook"),
			{"update_id": 1, "message": {"text": "hello", "chat": {"id": 99}}},
			format="json",
			HTTP_X_TELEGRAM_BOT_API_SECRET_TOKEN="test-webhook-secret",
		)
	assert ignored.status_code == status.HTTP_200_OK
	assert ignored.data["ok"] is True

	api_client.force_authenticate(user=customer)
	marked = api_client.post(reverse("notifications:notification-read-all"), {}, format="json")
	assert marked.status_code == status.HTTP_200_OK
	assert "marked_read" in marked.data


def _link_telegram(user, chat_id="4242"):
	return TelegramLink.objects.create(
		user=user,
		link_token=f"tok-{user.pk}",
		telegram_chat_id=chat_id,
		is_active=True,
	)


def _catalog_product():
	category = Category.objects.create(name="Notify Goods", is_active=True)
	return Product.objects.create(
		category=category,
		name="Notify Cardigan",
		description="Handmade",
		price=Decimal("100.00"),
		stock_quantity=8,
		status=Product.ProductStatus.ACTIVE,
		is_active=True,
	)


@pytest.mark.django_db
def test_linked_customer_gets_telegram_for_order_and_item_status(api_client, customer):
	product = _catalog_product()
	_link_telegram(customer)
	api_client.force_authenticate(user=customer)

	with patch("notifications.services.send_telegram_message", return_value=True) as send:
		api_client.post(
			reverse("orders:cart-add"),
			{"product_id": product.id, "quantity": 1},
			format="json",
		)
		created = api_client.post(reverse("orders:order-list"), {}, format="json")
		assert created.status_code == status.HTTP_201_CREATED
		order_id = created.data["id"]
		assert Notification.objects.filter(user=customer, event="order_placed").exists()
		assert send.called
		assert "Order placed" in send.call_args.args[1]

		admin = User.objects.create_user(
			email="notify-admin@example.com",
			full_name="Notify Admin",
			password="StrongPass!234",
			role=User.Role.ADMIN,
		)
		expert = User.objects.create_user(
			email="notify-expert@example.com",
			full_name="Notify Expert",
			password="StrongPass!234",
			role=User.Role.EXPERT,
		)
		order = Order.objects.get(pk=order_id)
		order.amount_paid = order.total_price
		order.status = Order.Status.PAYMENT_VERIFIED
		order.save(update_fields=["amount_paid", "status", "updated_at"])
		item = OrderItem.objects.get(order=order)

		admin_client = APIClient()
		admin_client.force_authenticate(user=admin)
		assigned = admin_client.post(
			reverse("orders:assign-item-expert", kwargs={"item_id": item.id}),
			{"expert_id": expert.id},
			format="json",
		)
		assert assigned.status_code == status.HTTP_200_OK

		send.reset_mock()
		expert_client = APIClient()
		expert_client.force_authenticate(user=expert)
		started = expert_client.post(
			reverse("orders:expert-item-start", kwargs={"item_id": item.id}),
			{"days": 4},
			format="json",
		)
		assert started.status_code == status.HTTP_200_OK
		events = set(
			Notification.objects.filter(user=customer).values_list("event", flat=True)
		)
		assert "item_production_started" in events
		assert "order_status_updated" in events
		telegram_texts = [call.args[1] for call in send.call_args_list]
		assert any("Making started" in text for text in telegram_texts)
		assert any("being made" in text for text in telegram_texts)

		send.reset_mock()
		finished = expert_client.post(
			reverse("orders:expert-item-complete", kwargs={"item_id": item.id}),
			{},
			format="json",
		)
		assert finished.status_code == status.HTTP_200_OK
		events = set(
			Notification.objects.filter(user=customer).values_list("event", flat=True)
		)
		assert "item_production_completed" in events
		telegram_texts = [call.args[1] for call in send.call_args_list]
		assert any("Item finished" in text for text in telegram_texts)
		assert any("completed" in text for text in telegram_texts)
