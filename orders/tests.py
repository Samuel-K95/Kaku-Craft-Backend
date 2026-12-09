from decimal import Decimal
from io import BytesIO

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient

from orders.models import Order, PaymentProof
from products.models import Category, Product

User = get_user_model()


@pytest.fixture
def api_client():
	return APIClient()


@pytest.fixture
def customer(db):
	return User.objects.create_user(
		email="buyer@example.com",
		full_name="Buyer",
		password="StrongPass!234",
		role=User.Role.CUSTOMER,
	)


@pytest.fixture
def admin_user(db):
	return User.objects.create_user(
		email="admin@example.com",
		full_name="Admin",
		password="StrongPass!234",
		role=User.Role.ADMIN,
	)


@pytest.fixture
def product(db):
	category = Category.objects.create(name="Cardigans", is_active=True)
	return Product.objects.create(
		category=category,
		name="Crochet Cardigan",
		description="Handmade cardigan",
		price=Decimal("100.00"),
		stock_quantity=20,
		status=Product.ProductStatus.ACTIVE,
		is_active=True,
	)


def _auth(client, user):
	client.force_authenticate(user=user)
	return client


def _image_upload(name="proof.png"):
	buffer = BytesIO()
	Image.new("RGB", (32, 32), color="red").save(buffer, format="PNG")
	return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


@pytest.mark.django_db
def test_cart_add_update_remove(api_client, customer, product):
	client = _auth(api_client, customer)
	add = client.post(
		reverse("orders:cart-add"),
		{"product_id": product.id, "quantity": 2},
		format="json",
	)
	assert add.status_code == status.HTTP_201_CREATED
	assert add.data["cart"]["item_count"] == 2
	item_id = add.data["item"]["id"]

	updated = client.patch(
		reverse("orders:cart-item", kwargs={"item_id": item_id}),
		{"quantity": 3},
		format="json",
	)
	assert updated.status_code == status.HTTP_200_OK
	assert updated.data["item"]["quantity"] == 3

	removed = client.delete(reverse("orders:cart-item", kwargs={"item_id": item_id}))
	assert removed.status_code == status.HTTP_200_OK
	assert removed.data["item_count"] == 0


@pytest.mark.django_db
def test_order_payment_flow_fifty_percent_rule(api_client, customer, admin_user, product):
	buyer = _auth(api_client, customer)
	buyer.post(
		reverse("orders:cart-add"),
		{"product_id": product.id, "quantity": 1},
		format="json",
	)
	created = buyer.post(reverse("orders:order-list"), {}, format="json")
	assert created.status_code == status.HTTP_201_CREATED
	order_id = created.data["id"]
	assert created.data["status"] == Order.Status.PENDING_PAYMENT
	assert Decimal(created.data["deposit_required"]) == Decimal("50.00")

	upload = buyer.post(
		reverse("orders:order-payment-proof-upload", kwargs={"order_id": order_id}),
		{"image": _image_upload(), "amount": "50.00", "kind": "deposit"},
		format="multipart",
	)
	assert upload.status_code == status.HTTP_201_CREATED
	proof_id = upload.data["id"]

	order = Order.objects.get(pk=order_id)
	assert order.status == Order.Status.PAYMENT_SUBMITTED

	admin = APIClient()
	admin.force_authenticate(user=admin_user)
	reviewed = admin.post(
		reverse("orders:order-payment-proof-review", kwargs={"proof_id": proof_id}),
		{"approve": True},
		format="json",
	)
	assert reviewed.status_code == status.HTTP_200_OK

	order.refresh_from_db()
	assert order.amount_paid == Decimal("50.00")
	assert order.status == Order.Status.IN_PROGRESS


@pytest.mark.django_db
def test_admin_cannot_skip_deposit_for_in_progress(api_client, customer, admin_user, product):
	buyer = _auth(api_client, customer)
	buyer.post(
		reverse("orders:cart-add"),
		{"product_id": product.id, "quantity": 1},
		format="json",
	)
	created = buyer.post(reverse("orders:order-list"), {}, format="json")
	order_id = created.data["id"]

	admin = APIClient()
	admin.force_authenticate(user=admin_user)
	# Force payment_verified without deposit via direct status abuse path.
	order = Order.objects.get(pk=order_id)
	order.status = Order.Status.PAYMENT_VERIFIED
	order.save(update_fields=["status"])

	response = admin.post(
		reverse("orders:order-status", kwargs={"order_id": order_id}),
		{"status": Order.Status.IN_PROGRESS},
		format="json",
	)
	assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_customer_can_upload_remaining_payment_proof_in_verified_or_progress(
	api_client, customer, admin_user, product
):
	buyer = _auth(api_client, customer)
	buyer.post(
		reverse("orders:cart-add"),
		{"product_id": product.id, "quantity": 1},
		format="json",
	)
	created = buyer.post(reverse("orders:order-list"), {}, format="json")
	order_id = created.data["id"]

	# Upload and approve deposit
	upload = buyer.post(
		reverse("orders:order-payment-proof-upload", kwargs={"order_id": order_id}),
		{"image": _image_upload("deposit.png"), "amount": "50.00", "kind": "deposit"},
		format="multipart",
	)
	assert upload.status_code == status.HTTP_201_CREATED
	proof_id = upload.data["id"]

	admin = APIClient()
	admin.force_authenticate(user=admin_user)
	admin.post(
		reverse("orders:order-payment-proof-review", kwargs={"proof_id": proof_id}),
		{"approve": True},
		format="json",
	)

	order = Order.objects.get(pk=order_id)
	assert order.status == Order.Status.IN_PROGRESS

	# Customer attempts to upload remaining 50% proof while order is IN_PROGRESS
	remaining_upload = buyer.post(
		reverse("orders:order-payment-proof-upload", kwargs={"order_id": order_id}),
		{"image": _image_upload("remaining.png"), "amount": "50.00", "kind": "remaining"},
		format="multipart",
	)
	assert remaining_upload.status_code == status.HTTP_201_CREATED

@pytest.fixture
def expert(db):
	return User.objects.create_user(
		email="expert@example.com",
		full_name="Expert One",
		password="StrongPass!234",
		role=User.Role.EXPERT,
	)


def _paid_order(customer, product, production_days=10):
	product.production_days = production_days
	product.save(update_fields=["production_days", "updated_at"])
	order = Order.objects.create(
		user=customer,
		total_price=product.price,
		amount_paid=product.price,
		status=Order.Status.PAYMENT_VERIFIED,
		shipping_address="Addis",
	)
	from orders.models import OrderItem

	OrderItem.objects.create(
		order=order,
		product=product,
		product_name=product.name,
		unit_price=product.price,
		quantity=1,
		line_total=product.price,
	)
	return order


@pytest.mark.django_db
def test_queue_assign_before_deposit_waits(api_client, customer, admin_user, expert, product):
	order = Order.objects.create(
		user=customer,
		total_price=Decimal("100.00"),
		amount_paid=Decimal("0.00"),
		status=Order.Status.PENDING_PAYMENT,
	)
	from orders.models import OrderItem

	OrderItem.objects.create(
		order=order,
		product=product,
		product_name=product.name,
		unit_price=product.price,
		quantity=1,
		line_total=product.price,
	)
	admin = _auth(api_client, admin_user)
	res = admin.post(
		reverse("orders:assign-expert", kwargs={"order_id": order.id}),
		{"expert_id": expert.id},
		format="json",
	)
	assert res.status_code == status.HTTP_200_OK
	order.refresh_from_db()
	assert order.assigned_expert_id == expert.id
	assert order.queue_entered_at is None
	assert order.queue_position is None

	# Deposit unlocks queue membership for the already-assigned expert.
	buyer = _auth(APIClient(), customer)
	upload = buyer.post(
		reverse("orders:order-payment-proof-upload", kwargs={"order_id": order.id}),
		{"image": _image_upload("deposit-queue.png"), "amount": "50.00", "kind": "deposit"},
		format="multipart",
	)
	assert upload.status_code == status.HTTP_201_CREATED
	admin.post(
		reverse("orders:order-payment-proof-review", kwargs={"proof_id": upload.data["id"]}),
		{"approve": True},
		format="json",
	)
	order.refresh_from_db()
	assert order.has_minimum_deposit
	assert order.queue_entered_at is not None
	assert order.queue_position == 1
	assert order.estimated_ready_at is not None
	assert order.production_days_base is not None


@pytest.mark.django_db
def test_queue_fifo_and_override_and_complete(api_client, customer, admin_user, expert, product):
	from datetime import timedelta

	from django.utils import timezone

	from orders.queue import recompute_expert_queue

	o1 = _paid_order(customer, product, production_days=5)
	product2 = Product.objects.create(
		category=product.category,
		name="Second Piece",
		description="x",
		price=Decimal("80.00"),
		stock_quantity=5,
		production_days=7,
		status=Product.ProductStatus.ACTIVE,
		is_active=True,
	)
	o2 = _paid_order(customer, product2, production_days=7)

	admin = _auth(APIClient(), admin_user)
	a1 = admin.post(
		reverse("orders:assign-expert", kwargs={"order_id": o1.id}),
		{"expert_id": expert.id},
		format="json",
	)
	a2 = admin.post(
		reverse("orders:assign-expert", kwargs={"order_id": o2.id}),
		{"expert_id": expert.id},
		format="json",
	)
	assert a1.status_code == status.HTTP_200_OK
	assert a2.status_code == status.HTTP_200_OK
	o1.refresh_from_db()
	o2.refresh_from_db()
	assert o1.queue_position == 1
	assert o2.queue_position == 2
	assert o1.estimated_ready_at is not None
	assert o2.estimated_ready_at is not None
	assert o2.estimated_ready_at >= o1.estimated_ready_at
	assert o1.production_days_base == 5
	assert o2.production_days_base == 7

	# Expert overrides first job to 10 days → second ETA moves out
	expert_client = _auth(APIClient(), expert)
	start = expert_client.post(
		reverse("orders:expert-start", kwargs={"order_id": o1.id}),
		{"days": 10},
		format="json",
	)
	assert start.status_code == status.HTTP_200_OK
	o1.refresh_from_db()
	o2.refresh_from_db()
	assert o1.production_days_override == 10
	assert o1.queue_position == 1
	assert o2.queue_position == 2
	first_ready = o1.estimated_ready_at
	second_ready = o2.estimated_ready_at
	assert second_ready == first_ready + timedelta(days=7)

	# Completing head job advances the queue
	done = expert_client.post(
		reverse("orders:expert-complete", kwargs={"order_id": o1.id}),
		{},
		format="json",
	)
	assert done.status_code == status.HTTP_200_OK
	o2.refresh_from_db()
	assert o2.queue_position == 1
	assert o2.estimated_ready_at is not None


@pytest.mark.django_db
def test_estimated_days_remaining_counts_down(customer, product, expert):
	from datetime import timedelta

	from django.utils import timezone

	from orders.queue import maybe_enter_queue, recompute_expert_queue

	order = _paid_order(customer, product, production_days=4)
	order.assigned_expert = expert
	order.assigned_at = timezone.now()
	order.save(update_fields=["assigned_expert", "assigned_at", "updated_at"])
	maybe_enter_queue(order)
	recompute_expert_queue(expert.id)
	order.refresh_from_db()
	assert order.estimated_ready_at is not None
	remaining_today = order.estimated_days_remaining
	assert remaining_today is not None and remaining_today >= 1

	# Simulate clock by moving ready date earlier relative to "today"
	order.estimated_ready_at = timezone.localdate() + timedelta(days=1)
	order.save(update_fields=["estimated_ready_at", "updated_at"])
	assert order.estimated_days_remaining == 1
	order.estimated_ready_at = timezone.localdate()
	order.save(update_fields=["estimated_ready_at", "updated_at"])
	assert order.estimated_days_remaining == 0


@pytest.mark.django_db
def test_experts_workload_endpoint(api_client, admin_user, expert, customer, product):
	order = _paid_order(customer, product, production_days=3)
	admin = _auth(api_client, admin_user)
	admin.post(
		reverse("orders:assign-expert", kwargs={"order_id": order.id}),
		{"expert_id": expert.id},
		format="json",
	)
	res = admin.get(reverse("orders:experts-workload"))
	assert res.status_code == status.HTTP_200_OK
	row = next(r for r in res.data if r["expert_id"] == expert.id)
	assert row["open_jobs"] == 1
	assert row["projected_clear_date"] is not None
