from decimal import Decimal
from io import BytesIO

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient

from orders.models import CustomOrder, Order, OrderItem, PaymentProof
from products.models import Category, Product, ProductSizeVariant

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
def test_cart_requires_size_when_variants_exist(api_client, customer, product):
	ProductSizeVariant.objects.create(product=product, size="Medium", stock_quantity=5)
	ProductSizeVariant.objects.create(product=product, size="Large", stock_quantity=5)
	client = _auth(api_client, customer)

	missing = client.post(
		reverse("orders:cart-add"),
		{"product_id": product.id, "quantity": 1},
		format="json",
	)
	assert missing.status_code == status.HTTP_400_BAD_REQUEST

	medium = client.post(
		reverse("orders:cart-add"),
		{"product_id": product.id, "quantity": 1, "size": "Medium"},
		format="json",
	)
	assert medium.status_code == status.HTTP_201_CREATED
	assert medium.data["item"]["size"] == "Medium"

	large = client.post(
		reverse("orders:cart-add"),
		{"product_id": product.id, "quantity": 2, "size": "Large"},
		format="json",
	)
	assert large.status_code == status.HTTP_201_CREATED
	assert large.data["cart"]["item_count"] == 3
	assert len(large.data["cart"]["items"]) == 2


@pytest.mark.django_db
def test_order_snapshots_size_and_decrements_variant(api_client, customer, product):
	ProductSizeVariant.objects.create(product=product, size="Medium", stock_quantity=4)
	ProductSizeVariant.objects.create(product=product, size="Large", stock_quantity=6)
	client = _auth(api_client, customer)
	client.post(
		reverse("orders:cart-add"),
		{"product_id": product.id, "quantity": 2, "size": "Medium"},
		format="json",
	)
	created = client.post(reverse("orders:order-list"), {}, format="json")
	assert created.status_code == status.HTTP_201_CREATED
	order = Order.objects.get(pk=created.data["id"])
	line = OrderItem.objects.get(order=order)
	assert line.size == "Medium"
	assert line.quantity == 2
	medium = ProductSizeVariant.objects.get(product=product, size="Medium")
	large = ProductSizeVariant.objects.get(product=product, size="Large")
	assert medium.stock_quantity == 2
	assert large.stock_quantity == 6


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
	assert order.status == Order.Status.PAYMENT_VERIFIED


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
	assert order.status == Order.Status.PAYMENT_VERIFIED

	# Customer attempts to upload remaining 50% proof while deposit is verified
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


def _paid_order(customer, product, production_days=10, quantity=1):
	product.production_days = production_days
	product.save(update_fields=["production_days", "updated_at"])
	line_total = product.price * quantity
	order = Order.objects.create(
		user=customer,
		total_price=line_total,
		amount_paid=line_total,
		status=Order.Status.PAYMENT_VERIFIED,
		shipping_address="Addis",
	)
	item = OrderItem.objects.create(
		order=order,
		product=product,
		product_name=product.name,
		unit_price=product.price,
		quantity=quantity,
		line_total=line_total,
	)
	return order, item


def _assign_item(admin_client, item_id, expert_id):
	return admin_client.post(
		reverse("orders:assign-item-expert", kwargs={"item_id": item_id}),
		{"expert_id": expert_id},
		format="json",
	)


@pytest.mark.django_db
def test_queue_assign_before_deposit_waits(api_client, customer, admin_user, expert, product):
	order = Order.objects.create(
		user=customer,
		total_price=Decimal("100.00"),
		amount_paid=Decimal("0.00"),
		status=Order.Status.PENDING_PAYMENT,
	)
	item = OrderItem.objects.create(
		order=order,
		product=product,
		product_name=product.name,
		unit_price=product.price,
		quantity=1,
		line_total=product.price,
	)
	admin = _auth(api_client, admin_user)
	res = _assign_item(admin, item.id, expert.id)
	assert res.status_code == status.HTTP_200_OK
	item.refresh_from_db()
	assert item.assigned_expert_id == expert.id
	assert item.queue_entered_at is None
	assert item.queue_position is None

	# Deposit unlocks queue membership for the already-assigned line.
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
	item.refresh_from_db()
	assert order.has_minimum_deposit
	assert order.status == Order.Status.PAYMENT_VERIFIED
	assert item.queue_entered_at is not None
	assert item.queue_position == 1
	assert item.estimated_ready_at is not None
	assert item.production_days_base is not None


@pytest.mark.django_db
def test_queue_fifo_and_override_and_complete(api_client, customer, admin_user, expert, product):
	from datetime import timedelta

	o1, i1 = _paid_order(customer, product, production_days=5)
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
	o2, i2 = _paid_order(customer, product2, production_days=7)

	admin = _auth(APIClient(), admin_user)
	a1 = _assign_item(admin, i1.id, expert.id)
	a2 = _assign_item(admin, i2.id, expert.id)
	assert a1.status_code == status.HTTP_200_OK
	assert a2.status_code == status.HTTP_200_OK
	i1.refresh_from_db()
	i2.refresh_from_db()
	assert i1.queue_position == 1
	assert i2.queue_position == 2
	assert i1.estimated_ready_at is not None
	assert i2.estimated_ready_at is not None
	assert i2.estimated_ready_at >= i1.estimated_ready_at
	assert i1.production_days_base == 5
	assert i2.production_days_base == 7

	# Expert overrides first job to 10 days → second ETA moves out
	expert_client = _auth(APIClient(), expert)
	start = expert_client.post(
		reverse("orders:expert-item-start", kwargs={"item_id": i1.id}),
		{"days": 10},
		format="json",
	)
	assert start.status_code == status.HTTP_200_OK
	i1.refresh_from_db()
	i2.refresh_from_db()
	o1.refresh_from_db()
	assert o1.status == Order.Status.IN_PROGRESS
	assert i1.production_days_override == 10
	assert i1.queue_position == 1
	assert i2.queue_position == 2
	first_ready = i1.estimated_ready_at
	second_ready = i2.estimated_ready_at
	assert second_ready == first_ready + timedelta(days=7)

	# Completing head job advances the queue
	done = expert_client.post(
		reverse("orders:expert-item-complete", kwargs={"item_id": i1.id}),
		{},
		format="json",
	)
	assert done.status_code == status.HTTP_200_OK
	i2.refresh_from_db()
	assert i2.queue_position == 1
	assert i2.estimated_ready_at is not None


@pytest.mark.django_db
def test_two_lines_two_experts_independent_queues(
	api_client, customer, admin_user, expert, product
):
	expert2 = User.objects.create_user(
		email="expert2@example.com",
		full_name="Expert Two",
		password="StrongPass!234",
		role=User.Role.EXPERT,
	)
	product2 = Product.objects.create(
		category=product.category,
		name="Second Line",
		description="x",
		price=Decimal("60.00"),
		stock_quantity=5,
		production_days=4,
		status=Product.ProductStatus.ACTIVE,
		is_active=True,
	)
	order = Order.objects.create(
		user=customer,
		total_price=product.price + product2.price,
		amount_paid=product.price + product2.price,
		status=Order.Status.PAYMENT_VERIFIED,
	)
	item_a = OrderItem.objects.create(
		order=order,
		product=product,
		product_name=product.name,
		unit_price=product.price,
		quantity=1,
		line_total=product.price,
	)
	item_b = OrderItem.objects.create(
		order=order,
		product=product2,
		product_name=product2.name,
		unit_price=product2.price,
		quantity=1,
		line_total=product2.price,
	)
	admin = _auth(api_client, admin_user)
	assert _assign_item(admin, item_a.id, expert.id).status_code == status.HTTP_200_OK
	assert _assign_item(admin, item_b.id, expert2.id).status_code == status.HTTP_200_OK
	item_a.refresh_from_db()
	item_b.refresh_from_db()
	assert item_a.queue_position == 1
	assert item_b.queue_position == 1
	assert item_a.assigned_expert_id == expert.id
	assert item_b.assigned_expert_id == expert2.id

	buyer = _auth(APIClient(), customer)
	detail = buyer.get(reverse("orders:order-detail", kwargs={"pk": order.id}))
	assert detail.status_code == status.HTTP_200_OK
	by_id = {row["id"]: row for row in detail.data["items"]}
	assert by_id[item_a.id]["production_status"] == "not_started"
	assert by_id[item_b.id]["production_status"] == "not_started"
	assert by_id[item_a.id]["assigned_expert"] == expert.id


@pytest.mark.django_db
def test_qty_greater_than_one_stays_one_job(api_client, customer, admin_user, expert, product):
	order, item = _paid_order(customer, product, production_days=3, quantity=3)
	admin = _auth(api_client, admin_user)
	res = _assign_item(admin, item.id, expert.id)
	assert res.status_code == status.HTTP_200_OK
	assert OrderItem.objects.filter(order=order).count() == 1
	expert_client = _auth(APIClient(), expert)
	jobs = expert_client.get(reverse("orders:expert-jobs"))
	assert jobs.status_code == status.HTTP_200_OK
	mine = [j for j in jobs.data if j["id"] == item.id]
	assert len(mine) == 1
	assert mine[0]["quantity"] == 3


@pytest.mark.django_db
def test_estimated_days_remaining_counts_down(customer, product, expert):
	from datetime import timedelta

	from django.utils import timezone

	from orders.queue import maybe_enter_queue, recompute_expert_queue

	order, item = _paid_order(customer, product, production_days=4)
	item.assigned_expert = expert
	item.assigned_at = timezone.now()
	item.save(update_fields=["assigned_expert", "assigned_at"])
	maybe_enter_queue(item)
	recompute_expert_queue(expert.id)
	item.refresh_from_db()
	assert item.estimated_ready_at is not None
	remaining_today = item.estimated_days_remaining
	assert remaining_today is not None and remaining_today >= 1

	item.estimated_ready_at = timezone.localdate() + timedelta(days=1)
	item.save(update_fields=["estimated_ready_at"])
	assert item.estimated_days_remaining == 1
	item.estimated_ready_at = timezone.localdate()
	item.save(update_fields=["estimated_ready_at"])
	assert item.estimated_days_remaining == 0


@pytest.mark.django_db
def test_experts_workload_endpoint(api_client, admin_user, expert, customer, product):
	_order, item = _paid_order(customer, product, production_days=3)
	admin = _auth(api_client, admin_user)
	_assign_item(admin, item.id, expert.id)
	res = admin.get(reverse("orders:experts-workload"))
	assert res.status_code == status.HTTP_200_OK
	row = next(r for r in res.data if r["expert_id"] == expert.id)
	assert row["open_jobs"] == 1
	assert row["projected_clear_date"] is not None


@pytest.mark.django_db
def test_expert_update_days_preserves_started_at_and_complete_is_idempotent(
	api_client, customer, admin_user, expert, product
):
	order, item = _paid_order(customer, product, production_days=6)
	admin = _auth(api_client, admin_user)
	_assign_item(admin, item.id, expert.id)
	expert_client = _auth(APIClient(), expert)
	start = expert_client.post(
		reverse("orders:expert-item-start", kwargs={"item_id": item.id}),
		{"days": 6},
		format="json",
	)
	assert start.status_code == status.HTTP_200_OK
	item.refresh_from_db()
	order.refresh_from_db()
	started_at = item.expert_started_at
	assert started_at is not None
	assert item.production_status == "in_progress"
	assert order.status == Order.Status.IN_PROGRESS

	update = expert_client.post(
		reverse("orders:expert-item-start", kwargs={"item_id": item.id}),
		{"days": 9},
		format="json",
	)
	assert update.status_code == status.HTTP_200_OK
	item.refresh_from_db()
	assert item.production_days_override == 9
	assert item.expert_started_at == started_at

	done = expert_client.post(
		reverse("orders:expert-item-complete", kwargs={"item_id": item.id}),
		{},
		format="json",
	)
	assert done.status_code == status.HTTP_200_OK
	order.refresh_from_db()
	assert order.status == Order.Status.COMPLETED
	again = expert_client.post(
		reverse("orders:expert-item-complete", kwargs={"item_id": item.id}),
		{},
		format="json",
	)
	assert again.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.django_db
def test_expert_jobs_hide_cancelled_and_waiting_deposit_stays_not_started(
	api_client, customer, admin_user, expert, product
):
	waiting = Order.objects.create(
		user=customer,
		total_price=Decimal("100.00"),
		amount_paid=Decimal("0.00"),
		status=Order.Status.PENDING_PAYMENT,
	)
	waiting_item = OrderItem.objects.create(
		order=waiting,
		product=product,
		product_name=product.name,
		unit_price=product.price,
		quantity=1,
		line_total=product.price,
	)
	admin = _auth(api_client, admin_user)
	_assign_item(admin, waiting_item.id, expert.id)
	cancelled, cancelled_item = _paid_order(customer, product, production_days=3)
	_assign_item(admin, cancelled_item.id, expert.id)
	cancelled.status = Order.Status.CANCELLED
	cancelled.save(update_fields=["status", "updated_at"])

	expert_client = _auth(APIClient(), expert)
	jobs = expert_client.get(reverse("orders:expert-jobs"))
	assert jobs.status_code == status.HTTP_200_OK
	ids = {row["id"] for row in jobs.data}
	assert waiting_item.id in ids
	assert cancelled_item.id not in ids
	waiting_row = next(row for row in jobs.data if row["id"] == waiting_item.id)
	assert waiting_row["production_status"] == "not_started"
	assert waiting_row["has_minimum_deposit"] is False
	assert waiting_row["order_id"] == waiting.id


@pytest.mark.django_db
def test_cancel_in_progress_restores_stock(api_client, customer, admin_user, product):
	buyer = _auth(api_client, customer)
	buyer.post(
		reverse("orders:cart-add"),
		{"product_id": product.id, "quantity": 2},
		format="json",
	)
	created = buyer.post(reverse("orders:order-list"), {}, format="json")
	assert created.status_code == status.HTTP_201_CREATED
	order_id = created.data["id"]

	upload = buyer.post(
		reverse("orders:order-payment-proof-upload", kwargs={"order_id": order_id}),
		{"image": _image_upload("cancel-stock.png"), "amount": "100.00", "kind": "deposit"},
		format="multipart",
	)
	assert upload.status_code == status.HTTP_201_CREATED

	admin = _auth(APIClient(), admin_user)
	product.refresh_from_db()
	# Inventory is reserved at checkout (before deposit approve).
	assert product.stock_quantity == 18

	admin.post(
		reverse("orders:order-payment-proof-review", kwargs={"proof_id": upload.data["id"]}),
		{"approve": True},
		format="json",
	)
	product.refresh_from_db()
	assert product.stock_quantity == 18

	order = Order.objects.get(pk=order_id)
	assert order.status == Order.Status.PAYMENT_VERIFIED
	assert order.stock_adjusted is True

	cancelled = admin.post(
		reverse("orders:order-status", kwargs={"order_id": order_id}),
		{"status": "cancelled"},
		format="json",
	)
	assert cancelled.status_code == status.HTTP_200_OK
	assert cancelled.data["status"] == Order.Status.CANCELLED

	product.refresh_from_db()
	assert product.stock_quantity == 20
	order.refresh_from_db()
	assert order.stock_adjusted is False


@pytest.mark.django_db
def test_custom_order_status_rejects_invalid_payload(api_client, customer, admin_user):
	custom = CustomOrder.objects.create(
		customer=customer,
		description="Custom blanket",
		reference_image=_image_upload("custom-ref.png"),
		status=CustomOrder.Status.AWAITING_PAYMENT,
		quoted_price=Decimal("200.00"),
		amount_paid=Decimal("100.00"),
		customer_confirmed=True,
	)
	admin = _auth(api_client, admin_user)

	missing = admin.post(
		reverse("orders:custom-order-status", kwargs={"pk": custom.pk}),
		{},
		format="json",
	)
	assert missing.status_code == status.HTTP_400_BAD_REQUEST
	assert "status" in missing.data

	invalid = admin.post(
		reverse("orders:custom-order-status", kwargs={"pk": custom.pk}),
		{"status": "not_a_real_status"},
		format="json",
	)
	assert invalid.status_code == status.HTTP_400_BAD_REQUEST
	assert "status" in invalid.data


@pytest.mark.django_db
def test_expert_workload_serialized_shape(api_client, admin_user):
	User.objects.create_user(
		email="expert@example.com",
		full_name="Expert One",
		password="StrongPass!234",
		role=User.Role.EXPERT,
	)
	admin = _auth(api_client, admin_user)
	response = admin.get(reverse("orders:experts-workload"))
	assert response.status_code == status.HTTP_200_OK
	assert isinstance(response.data, list)
	assert response.data
	row = response.data[0]
	assert set(row.keys()) >= {
		"expert_id",
		"expert_name",
		"expert_email",
		"open_jobs",
		"projected_clear_date",
		"total_production_days",
	}


@pytest.mark.django_db
def test_admin_creates_order_for_new_offline_customer_with_payment(api_client, admin_user, product):
	client = _auth(api_client, admin_user)
	response = client.post(
		reverse("orders:admin-create-order"),
		{
			"new_customer": {"full_name": "Phone Buyer", "phone": "+251911000111"},
			"items": [
				{"product_id": product.id, "quantity": 1},
				{"product_id": product.id, "quantity": 1},
			],
			"channel": "phone",
			"shipping_address": "Bole, Addis Ababa",
			"payment": {"amount": "100.00", "method": "cash"},
		},
		format="json",
	)
	assert response.status_code == status.HTTP_201_CREATED, response.data

	order = Order.objects.get(pk=response.data["id"])
	assert order.channel == Order.Channel.PHONE
	assert order.placed_by == admin_user
	assert order.total_price == Decimal("200.00")
	assert order.items.count() == 1  # duplicate lines merged
	assert order.items.get().quantity == 2
	assert order.amount_paid == Decimal("100.00")
	assert order.status == Order.Status.PAYMENT_VERIFIED

	customer = order.user
	assert customer.role == User.Role.CUSTOMER
	assert customer.phone == "+251911000111"
	assert customer.has_placeholder_email
	assert not customer.has_usable_password()
	assert response.data["customer"]["email"] == ""

	proof = order.payment_proofs.get()
	assert proof.status == PaymentProof.VerificationStatus.APPROVED
	assert proof.method == PaymentProof.Method.CASH
	assert proof.reviewed_by == admin_user
	assert not proof.image

	product.refresh_from_db()
	assert product.stock_quantity == 18


@pytest.mark.django_db
def test_admin_create_order_validation(api_client, admin_user, customer, product):
	client = _auth(api_client, admin_user)
	url = reverse("orders:admin-create-order")
	line = [{"product_id": product.id, "quantity": 1}]

	neither = client.post(url, {"items": line}, format="json")
	assert neither.status_code == status.HTTP_400_BAD_REQUEST

	dup_email = client.post(
		url,
		{"new_customer": {"full_name": "Dup", "email": customer.email}, "items": line},
		format="json",
	)
	assert dup_email.status_code == status.HTTP_400_BAD_REQUEST
	assert User.objects.filter(full_name="Dup").count() == 0

	too_many = client.post(
		url,
		{"customer_id": customer.id, "items": [{"product_id": product.id, "quantity": 50}]},
		format="json",
	)
	assert too_many.status_code == status.HTTP_400_BAD_REQUEST

	overpay = client.post(
		url,
		{"customer_id": customer.id, "items": line, "payment": {"amount": "500.00"}},
		format="json",
	)
	assert overpay.status_code == status.HTTP_400_BAD_REQUEST
	assert not Order.objects.filter(user=customer).exists()


@pytest.mark.django_db
def test_admin_order_endpoints_require_admin(api_client, customer, product):
	client = _auth(api_client, customer)
	created = client.post(
		reverse("orders:admin-create-order"),
		{"customer_id": customer.id, "items": [{"product_id": product.id, "quantity": 1}]},
		format="json",
	)
	assert created.status_code == status.HTTP_403_FORBIDDEN

	order = Order.objects.create(user=customer, total_price=Decimal("100.00"))
	paid = client.post(
		reverse("orders:order-record-payment", kwargs={"order_id": order.id}),
		{"amount": "100.00", "method": "cash"},
		format="json",
	)
	assert paid.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_record_payment_for_existing_customer_order(api_client, admin_user, customer, product):
	client = _auth(api_client, admin_user)
	created = client.post(
		reverse("orders:admin-create-order"),
		{
			"customer_id": customer.id,
			"items": [{"product_id": product.id, "quantity": 2}],
			"channel": "instagram",
		},
		format="json",
	)
	assert created.status_code == status.HTTP_201_CREATED, created.data
	order_id = created.data["id"]
	assert created.data["status"] == Order.Status.PENDING_PAYMENT
	assert created.data["customer"]["email"] == customer.email

	url = reverse("orders:order-record-payment", kwargs={"order_id": order_id})
	small = client.post(url, {"amount": "40.00", "method": "mobile_money"}, format="json")
	assert small.status_code == status.HTTP_200_OK
	assert small.data["status"] == Order.Status.PENDING_PAYMENT

	deposit = client.post(url, {"amount": "60.00", "method": "bank_transfer"}, format="json")
	assert deposit.data["status"] == Order.Status.PAYMENT_VERIFIED
	assert deposit.data["has_minimum_deposit"] is True

	over = client.post(url, {"amount": "150.00", "method": "cash"}, format="json")
	assert over.status_code == status.HTTP_400_BAD_REQUEST

	rest = client.post(url, {"amount": "100.00", "method": "cash"}, format="json")
	assert rest.data["is_fully_paid"] is True

	kinds = list(
		PaymentProof.objects.filter(order_id=order_id).order_by("id").values_list("kind", flat=True)
	)
	assert kinds == [
		PaymentProof.PaymentKind.DEPOSIT,
		PaymentProof.PaymentKind.DEPOSIT,
		PaymentProof.PaymentKind.REMAINING,
	]


@pytest.mark.django_db
def test_customer_payment_proof_still_requires_image(api_client, customer, product):
	order = Order.objects.create(user=customer, total_price=Decimal("100.00"))
	client = _auth(api_client, customer)
	response = client.post(
		reverse("orders:order-payment-proof-upload", kwargs={"order_id": order.id}),
		{"amount": "50.00", "kind": "deposit"},
		format="multipart",
	)
	assert response.status_code == status.HTTP_400_BAD_REQUEST
	assert "image" in response.data


def _finish(expert_client, item_id):
	expert_client.post(
		reverse("orders:expert-item-start", kwargs={"item_id": item_id}), {"days": 3}, format="json"
	)
	return expert_client.post(
		reverse("orders:expert-item-complete", kwargs={"item_id": item_id}), {}, format="json"
	)


@pytest.mark.django_db
def test_expert_fee_set_at_assignment_and_paid_after_finish(
	api_client, customer, admin_user, expert, product
):
	order, item = _paid_order(customer, product)
	admin = _auth(api_client, admin_user)
	res = admin.post(
		reverse("orders:assign-item-expert", kwargs={"item_id": item.id}),
		{"expert_id": expert.id, "expert_fee": "35.50"},
		format="json",
	)
	assert res.status_code == status.HTTP_200_OK
	assert res.data["expert_fee"] == "35.50"
	assert res.data["expert_payout_status"] == "pending"

	# Not finished yet: cannot pay.
	early = admin.post(
		reverse("orders:expert-payouts-mark-paid"), {"item_ids": [item.id]}, format="json"
	)
	assert early.status_code == status.HTTP_400_BAD_REQUEST

	expert_client = _auth(APIClient(), expert)
	assert _finish(expert_client, item.id).status_code == status.HTTP_200_OK

	mine = expert_client.get(reverse("orders:expert-payouts"))
	assert mine.status_code == status.HTTP_200_OK
	assert mine.data["summary"]["due_total"] == "35.50"
	assert "experts" not in mine.data

	paid = admin.post(
		reverse("orders:expert-payouts-mark-paid"),
		{"item_ids": [item.id], "method": "mobile_money", "note": "telebirr 123"},
		format="json",
	)
	assert paid.status_code == status.HTTP_200_OK
	item.refresh_from_db()
	assert item.expert_paid_at is not None
	assert item.expert_paid_by_id == admin_user.id
	assert item.expert_payment_method == "mobile_money"

	# Paid lines lock the fee until marked unpaid.
	locked = admin.patch(
		reverse("orders:item-expert-fee", kwargs={"item_id": item.id}),
		{"expert_fee": "40.00"},
		format="json",
	)
	assert locked.status_code == status.HTTP_400_BAD_REQUEST

	ledger = admin.get(reverse("orders:expert-payouts"), {"status": "paid"})
	assert [row["id"] for row in ledger.data["results"]] == [item.id]
	assert ledger.data["experts"][0]["paid_total"] == "35.50"

	undo = admin.post(
		reverse("orders:expert-payouts-mark-unpaid"), {"item_ids": [item.id]}, format="json"
	)
	assert undo.status_code == status.HTTP_200_OK
	item.refresh_from_db()
	assert item.expert_paid_at is None
	assert item.expert_payout_status == "due"


@pytest.mark.django_db
def test_expert_fee_hidden_from_customers_and_other_experts_ledgers(
	api_client, customer, admin_user, expert, product
):
	order, item = _paid_order(customer, product)
	admin = _auth(api_client, admin_user)
	_assign_item(admin, item.id, expert.id)
	admin.patch(
		reverse("orders:item-expert-fee", kwargs={"item_id": item.id}),
		{"expert_fee": "20.00"},
		format="json",
	)

	buyer = _auth(APIClient(), customer)
	detail = buyer.get(reverse("orders:order-detail", kwargs={"pk": order.id}))
	assert detail.status_code == status.HTTP_200_OK
	assert "expert_fee" not in detail.data["items"][0]

	other = User.objects.create_user(
		email="expert2@example.com", full_name="Expert Two", password="StrongPass!234", role=User.Role.EXPERT
	)
	theirs = _auth(APIClient(), other).get(reverse("orders:expert-payouts"))
	assert theirs.data["results"] == []
	# Experts cannot peek at another expert by passing expert_id.
	peek = _auth(APIClient(), other).get(reverse("orders:expert-payouts"), {"expert_id": expert.id})
	assert peek.data["results"] == []

	assert buyer.get(reverse("orders:expert-payouts")).status_code == status.HTTP_403_FORBIDDEN
	assert (
		_auth(APIClient(), expert)
		.post(reverse("orders:expert-payouts-mark-paid"), {"item_ids": [item.id]}, format="json")
		.status_code
		== status.HTTP_403_FORBIDDEN
	)


@pytest.mark.django_db
def test_mark_paid_rejects_lines_without_fee(api_client, customer, admin_user, expert, product):
	order, item = _paid_order(customer, product)
	admin = _auth(api_client, admin_user)
	_assign_item(admin, item.id, expert.id)
	_finish(_auth(APIClient(), expert), item.id)
	item.refresh_from_db()
	assert item.expert_payout_status == "unset"
	res = admin.post(reverse("orders:expert-payouts-mark-paid"), {"item_ids": [item.id]}, format="json")
	assert res.status_code == status.HTTP_400_BAD_REQUEST
	assert "no fee" in str(res.data)
