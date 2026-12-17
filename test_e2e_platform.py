"""
End-to-end API journey covering the main Kaku Craft features in one flow.
"""

from datetime import timedelta
from decimal import Decimal
from io import BytesIO

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient

from cms.models import FAQEntry, SiteContent
from discounts.models import Discount
from orders.models import Order
from products.models import Category, Product

User = get_user_model()


def _image(name="proof.png"):
	buffer = BytesIO()
	Image.new("RGB", (48, 48), color="teal").save(buffer, format="PNG")
	return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def _client(user=None):
	client = APIClient()
	if user is not None:
		client.force_authenticate(user=user)
	return client


@pytest.fixture
def actors(db):
	customer = User.objects.create_user(
		email="e2e.customer@example.com",
		full_name="E2E Customer",
		password="StrongPass!234",
		role=User.Role.CUSTOMER,
	)
	admin = User.objects.create_user(
		email="e2e.admin@example.com",
		full_name="E2E Admin",
		password="StrongPass!234",
		role=User.Role.ADMIN,
	)
	expert = User.objects.create_user(
		email="e2e.expert@example.com",
		full_name="E2E Expert",
		password="StrongPass!234",
		role=User.Role.EXPERT,
	)
	return {"customer": customer, "admin": admin, "expert": expert}


@pytest.fixture
def catalog(db):
	category = Category.objects.create(name="E2E Cardigans", is_active=True)
	in_stock = Product.objects.create(
		category=category,
		name="E2E In Stock Wrap",
		description="Ready piece",
		price=Decimal("200.00"),
		stock_quantity=5,
		production_days=3,
		status=Product.ProductStatus.ACTIVE,
		is_active=True,
	)
	preorder = Product.objects.create(
		category=category,
		name="E2E Made To Order Shawl",
		description="OOS pre-order",
		price=Decimal("150.00"),
		stock_quantity=0,
		production_days=10,
		status=Product.ProductStatus.OUT_OF_STOCK,
		is_active=True,
	)
	return {"category": category, "in_stock": in_stock, "preorder": preorder}


@pytest.mark.django_db
def test_e2e_auth_catalog_cart_checkout_queue_review_messaging_cms(actors, catalog):
	customer = actors["customer"]
	admin = actors["admin"]
	expert = actors["expert"]
	in_stock = catalog["in_stock"]
	preorder = catalog["preorder"]

	# --- Auth: signup + signin ---
	anon = _client()
	signup = anon.post(
		reverse("users:signup"),
		{
			"email": "e2e.fresh@example.com",
			"full_name": "Fresh Buyer",
			"password": "StrongPass!234",
		},
		format="json",
	)
	assert signup.status_code == status.HTTP_201_CREATED

	signin = anon.post(
		reverse("users:signin"),
		{"email": customer.email, "password": "StrongPass!234"},
		format="json",
	)
	assert signin.status_code == status.HTTP_200_OK
	assert "access" in signin.data

	buyer = _client(customer)
	profile = buyer.get(reverse("users:profile"))
	assert profile.status_code == status.HTTP_200_OK
	assert profile.data["email"] == customer.email

	# --- Public catalog (active + OOS shoppable) ---
	products = anon.get(reverse("products:products-list"))
	assert products.status_code == status.HTTP_200_OK
	rows = products.data["results"] if isinstance(products.data, dict) else products.data
	ids = {row["id"] for row in rows}
	assert in_stock.id in ids
	assert preorder.id in ids

	detail = anon.get(reverse("products:products-detail", args=[preorder.slug]))
	assert detail.status_code == status.HTTP_200_OK
	assert detail.data["stock_quantity"] == 0

	# --- Wishlist (OOS allowed) ---
	wish = buyer.post(
		reverse("reviews:wishlist"),
		{"product_id": preorder.id},
		format="json",
	)
	assert wish.status_code == status.HTTP_201_CREATED

	# --- Cart: in-stock + made-to-order ---
	add_stock = buyer.post(
		reverse("orders:cart-add"),
		{"product_id": in_stock.id, "quantity": 1},
		format="json",
	)
	assert add_stock.status_code == status.HTTP_201_CREATED
	add_pre = buyer.post(
		reverse("orders:cart-add"),
		{"product_id": preorder.id, "quantity": 1},
		format="json",
	)
	assert add_pre.status_code == status.HTTP_201_CREATED
	cart = buyer.get(reverse("orders:cart-detail"))
	assert cart.status_code == status.HTTP_200_OK
	assert cart.data["item_count"] == 2

	# --- Automatic sale shows up in the shop and cart ---
	now = timezone.now()
	Discount.objects.create(
		name="E2E Ten",
		percent=Decimal("10"),
		applies_to_all=True,
		starts_at=now - timedelta(days=1),
		ends_at=now + timedelta(days=30),
		is_active=True,
	)
	listed = anon.get(reverse("products:products-detail", args=[in_stock.slug]))
	assert listed.data["discount"]["percent"] == "10.00"
	assert Decimal(listed.data["sale_price"]) < Decimal(listed.data["price"])
	cart = buyer.get(reverse("orders:cart-detail"))
	assert all(Decimal(i["unit_price"]) < Decimal(i["list_price"]) for i in cart.data["items"])

	# --- Checkout order ---
	order_res = buyer.post(
		reverse("orders:order-list"),
		{
			"shipping_address": "E2E Customer — Bole, Addis Ababa",
			"notes": "Contact: e2e.customer@example.com",
		},
		format="json",
	)
	assert order_res.status_code == status.HTTP_201_CREATED
	assert all(item["discount_percent"] == "10.00" for item in order_res.data["items"])
	order_id = order_res.data["id"]
	assert order_res.data["status"] == Order.Status.PENDING_PAYMENT
	deposit = Decimal(order_res.data["deposit_required"])
	assert deposit > 0

	# --- Payment proof with Telebirr-style customer note ---
	upload = buyer.post(
		reverse("orders:order-payment-proof-upload", kwargs={"order_id": order_id}),
		{
			"image": _image("telebirr.png"),
			"amount": str(deposit),
			"kind": "deposit",
			"note": "Paid via Telebirr · Telebirr Number: 0922346150 · Ref: TXN-E2E-1",
		},
		format="multipart",
	)
	assert upload.status_code == status.HTTP_201_CREATED
	proof_id = upload.data["id"]
	assert "Telebirr" in (upload.data.get("customer_note") or "")

	# --- Messaging after order ---
	thread = buyer.post(
		reverse("messaging:conversation-list"),
		{"subject": f"Order #{order_id}", "body": "Hi, confirming my deposit screenshot."},
		format="json",
	)
	assert thread.status_code == status.HTTP_201_CREATED
	conversation_id = thread.data["id"]

	admin_client = _client(admin)
	reply = admin_client.post(
		reverse("messaging:conversation-messages", kwargs={"pk": conversation_id}),
		{"body": "Received — reviewing payment now."},
		format="json",
	)
	assert reply.status_code == status.HTTP_201_CREATED

	# --- Admin approve deposit ---
	reviewed = admin_client.post(
		reverse("orders:order-payment-proof-review", kwargs={"proof_id": proof_id}),
		{"approve": True, "admin_note": "Matched Telebirr ref TXN-E2E-1"},
		format="json",
	)
	assert reviewed.status_code == status.HTTP_200_OK

	order_detail = buyer.get(reverse("orders:order-detail", kwargs={"pk": order_id}))
	assert order_detail.status_code == status.HTTP_200_OK
	assert order_detail.data["has_minimum_deposit"] is True
	assert order_detail.data["status"] in {
		Order.Status.PAYMENT_VERIFIED,
		Order.Status.IN_PROGRESS,
	}

	# --- Admin assign expert per line + workload ---
	item_ids = [row["id"] for row in order_detail.data["items"]]
	assert len(item_ids) >= 1
	item_id = item_ids[0]
	assign = admin_client.post(
		reverse("orders:assign-item-expert", kwargs={"item_id": item_id}),
		{"expert_id": expert.id},
		format="json",
	)
	assert assign.status_code == status.HTTP_200_OK
	assert assign.data["assigned_expert"] == expert.id
	assert assign.data["queue_entered_at"] is not None
	assert assign.data["queue_position"] == 1
	assert assign.data["estimated_ready_at"] is not None

	for other_id in item_ids[1:]:
		other_assign = admin_client.post(
			reverse("orders:assign-item-expert", kwargs={"item_id": other_id}),
			{"expert_id": expert.id},
			format="json",
		)
		assert other_assign.status_code == status.HTTP_200_OK

	workload = admin_client.get(reverse("orders:experts-workload"))
	assert workload.status_code == status.HTTP_200_OK
	row = next(r for r in workload.data if r["expert_id"] == expert.id)
	assert row["open_jobs"] >= 1

	# Idempotent same-expert assign keeps queue place
	pos_before = assign.data["queue_position"]
	reassign_same = admin_client.post(
		reverse("orders:assign-item-expert", kwargs={"item_id": item_id}),
		{"expert_id": expert.id},
		format="json",
	)
	assert reassign_same.status_code == status.HTTP_200_OK
	assert reassign_same.data["queue_position"] == pos_before

	# --- Expert desk ---
	expert_client = _client(expert)
	jobs = expert_client.get(reverse("orders:expert-jobs"))
	assert jobs.status_code == status.HTTP_200_OK
	job = next(j for j in jobs.data if j["id"] == item_id)
	assert job["order_id"] == order_id
	assert job["queue_position"] == 1
	assert job["has_minimum_deposit"] is True
	assert job["production_status"] == "not_started"
	assert job["shipping_address"]

	start = expert_client.post(
		reverse("orders:expert-item-start", kwargs={"item_id": item_id}),
		{"days": 8},
		format="json",
	)
	assert start.status_code == status.HTTP_200_OK
	assert start.data["production_days_override"] == 8
	assert start.data["production_status"] == "in_progress"
	started_at = start.data["expert_started_at"]

	update_days = expert_client.post(
		reverse("orders:expert-item-start", kwargs={"item_id": item_id}),
		{"days": 12},
		format="json",
	)
	assert update_days.status_code == status.HTTP_200_OK
	assert update_days.data["production_days_override"] == 12
	assert update_days.data["expert_started_at"] == started_at

	# Finish every line — order delivers only when all items are done.
	for lid in item_ids:
		if lid != item_id:
			started = expert_client.post(
				reverse("orders:expert-item-start", kwargs={"item_id": lid}),
				{"days": 5},
				format="json",
			)
			assert started.status_code == status.HTTP_200_OK
		done = expert_client.post(
			reverse("orders:expert-item-complete", kwargs={"item_id": lid}),
			{},
			format="json",
		)
		assert done.status_code == status.HTTP_200_OK
		assert done.data["expert_completed_at"] is not None
		assert done.data["production_status"] == "completed"

	order_after_done = buyer.get(reverse("orders:order-detail", kwargs={"pk": order_id}))
	assert order_after_done.status_code == status.HTTP_200_OK
	assert order_after_done.data["status"] in {
		Order.Status.DELIVERED,
		Order.Status.COMPLETED,
	}

	# Remaining balance proof while delivered
	remaining = Decimal(order_after_done.data["remaining_amount"])
	if remaining > 0:
		rem_upload = buyer.post(
			reverse("orders:order-payment-proof-upload", kwargs={"order_id": order_id}),
			{
				"image": _image("balance.png"),
				"amount": str(remaining),
				"kind": "remaining",
				"note": "Paid via CBE · Account Number: 1000123456789",
			},
			format="multipart",
		)
		assert rem_upload.status_code == status.HTTP_201_CREATED
		rem_review = admin_client.post(
			reverse(
				"orders:order-payment-proof-review",
				kwargs={"proof_id": rem_upload.data["id"]},
			),
			{"approve": True},
			format="json",
		)
		assert rem_review.status_code == status.HTTP_200_OK

	final_order = buyer.get(reverse("orders:order-detail", kwargs={"pk": order_id}))
	assert final_order.status_code == status.HTTP_200_OK
	if Decimal(final_order.data["remaining_amount"]) == 0:
		assert final_order.data["status"] == Order.Status.COMPLETED

		# --- Review after completion ---
		review = buyer.post(
			reverse("reviews:review-list"),
			{
				"product": in_stock.id,
				"order": order_id,
				"rating": 5,
				"comment": "Beautiful work from the studio.",
			},
			format="json",
		)
		assert review.status_code == status.HTTP_201_CREATED
		mod = admin_client.post(
			reverse("reviews:review-moderate", kwargs={"pk": review.data["id"]}),
			{"is_approved": True},
			format="json",
		)
		assert mod.status_code == status.HTTP_200_OK

	# --- Notifications list (may be empty but endpoint must work) ---
	notes = buyer.get(reverse("notifications:notification-list"))
	assert notes.status_code == status.HTTP_200_OK

	# --- CMS public + FAQ assistant ---
	SiteContent.objects.create(
		key="e2e-hero",
		section=SiteContent.Section.HOME_HERO,
		title="E2E Hero",
		body="Handmade for the journey",
		is_published=True,
	)
	FAQEntry.objects.create(
		question="How does the expert queue work?",
		answer="Jobs join the expert FIFO after the 50% deposit is verified.",
		keywords="queue,expert,deposit",
		is_active=True,
	)
	cms = anon.get(reverse("cms:content-list"))
	assert cms.status_code == status.HTTP_200_OK
	ask = anon.post(
		reverse("cms:assistant-ask"),
		{"question": "Tell me about the expert queue deposit"},
		format="json",
	)
	assert ask.status_code == status.HTTP_200_OK
	assert ask.data.get("answer")

	analytics = admin_client.get(reverse("cms:analytics"), {"range": "monthly"})
	assert analytics.status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_e2e_custom_order_quote_payment_and_production(actors):
	customer = actors["customer"]
	admin = actors["admin"]
	buyer = _client(customer)
	admin_client = _client(admin)

	created = buyer.post(
		reverse("orders:custom-order-list"),
		{"description": "Custom balloon-sleeve terracotta sweater", "reference_image": _image("ref.png")},
		format="multipart",
	)
	assert created.status_code == status.HTTP_201_CREATED
	custom_id = created.data["id"]

	decision = admin_client.post(
		reverse("orders:custom-order-decision", kwargs={"pk": custom_id}),
		{"approve": True, "quoted_price": "400.00", "admin_note": "Feasible in 3 weeks"},
		format="json",
	)
	assert decision.status_code == status.HTTP_200_OK

	confirm = buyer.post(reverse("orders:custom-order-confirm", kwargs={"pk": custom_id}), {})
	assert confirm.status_code == status.HTTP_200_OK

	detail = buyer.get(reverse("orders:custom-order-detail", kwargs={"pk": custom_id}))
	deposit = Decimal(detail.data["deposit_required"])
	assert deposit == Decimal("200.00")

	proof = buyer.post(
		reverse("orders:custom-order-payment-upload", kwargs={"pk": custom_id}),
		{
			"image": _image("custom-deposit.png"),
			"amount": str(deposit),
			"note": "Paid via Telebirr · Ref: CUSTOM-E2E",
		},
		format="multipart",
	)
	assert proof.status_code == status.HTTP_201_CREATED
	assert "Telebirr" in (proof.data.get("customer_note") or "")

	reviewed = admin_client.post(
		reverse(
			"orders:custom-order-payment-review",
			kwargs={"proof_id": proof.data["id"]},
		),
		{"approve": True},
		format="json",
	)
	assert reviewed.status_code == status.HTTP_200_OK
	assert reviewed.data["status"] == "in_progress"

	# Idempotent: already in production after deposit approve.
	start = admin_client.post(
		reverse("orders:custom-order-status", kwargs={"pk": custom_id}),
		{"status": "in_progress"},
		format="json",
	)
	assert start.status_code == status.HTTP_200_OK
	assert start.data["status"] == "in_progress"

	# Pay remaining balance before completion.
	remaining_detail = buyer.get(reverse("orders:custom-order-detail", kwargs={"pk": custom_id}))
	remaining = Decimal(remaining_detail.data["remaining_amount"])
	assert remaining > 0
	balance_proof = buyer.post(
		reverse("orders:custom-order-payment-upload", kwargs={"pk": custom_id}),
		{
			"image": _image("custom-balance.png"),
			"amount": str(remaining),
			"note": "Paid via CBE · Ref: CUSTOM-BAL",
		},
		format="multipart",
	)
	assert balance_proof.status_code == status.HTTP_201_CREATED
	admin_client.post(
		reverse(
			"orders:custom-order-payment-review",
			kwargs={"proof_id": balance_proof.data["id"]},
		),
		{"approve": True},
		format="json",
	)

	finish = admin_client.post(
		reverse("orders:custom-order-status", kwargs={"pk": custom_id}),
		{"status": "completed"},
		format="json",
	)
	assert finish.status_code == status.HTTP_200_OK
	assert finish.data["status"] == "completed"


@pytest.mark.django_db
def test_e2e_assign_before_deposit_then_expert_cannot_start_until_paid(actors, catalog):
	customer = actors["customer"]
	admin = actors["admin"]
	expert = actors["expert"]
	product = catalog["preorder"]

	buyer = _client(customer)
	admin_client = _client(admin)
	expert_client = _client(expert)

	buyer.post(
		reverse("orders:cart-add"),
		{"product_id": product.id, "quantity": 1},
		format="json",
	)
	order_res = buyer.post(
		reverse("orders:order-list"),
		{"shipping_address": "Waiting deposit lane", "notes": ""},
		format="json",
	)
	assert order_res.status_code == status.HTTP_201_CREATED
	order_id = order_res.data["id"]
	item_id = order_res.data["items"][0]["id"]

	assign = admin_client.post(
		reverse("orders:assign-item-expert", kwargs={"item_id": item_id}),
		{"expert_id": expert.id},
		format="json",
	)
	assert assign.status_code == status.HTTP_200_OK
	assert assign.data["queue_entered_at"] is None
	assert assign.data["queue_position"] is None

	blocked = expert_client.post(
		reverse("orders:expert-item-start", kwargs={"item_id": item_id}),
		{"days": 7},
		format="json",
	)
	assert blocked.status_code == status.HTTP_400_BAD_REQUEST

	deposit = Decimal(order_res.data["deposit_required"])
	upload = buyer.post(
		reverse("orders:order-payment-proof-upload", kwargs={"order_id": order_id}),
		{"image": _image(), "amount": str(deposit), "kind": "deposit"},
		format="multipart",
	)
	assert upload.status_code == status.HTTP_201_CREATED
	admin_client.post(
		reverse("orders:order-payment-proof-review", kwargs={"proof_id": upload.data["id"]}),
		{"approve": True},
		format="json",
	)

	jobs = expert_client.get(reverse("orders:expert-jobs"))
	job = next(j for j in jobs.data if j["id"] == item_id)
	assert job["queue_position"] == 1
	assert job["has_minimum_deposit"] is True

	start = expert_client.post(
		reverse("orders:expert-item-start", kwargs={"item_id": item_id}),
		{"days": 7},
		format="json",
	)
	assert start.status_code == status.HTTP_200_OK
	assert start.data["production_status"] == "in_progress"
