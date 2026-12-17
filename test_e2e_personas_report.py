"""
Comprehensive multi-persona E2E suite with step-level reporting.

Personas: anonymous visitor, customer, expert, admin, super_admin.
Writes Backend/e2e_persona_report.json after the full journey.
"""

from __future__ import annotations

import json
from datetime import timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path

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
from orders.models import CustomOrder, Order, OrderItem
from products.models import Category, Product, ProductSizeVariant

User = get_user_model()
REPORT_PATH = Path(__file__).resolve().parent / "e2e_persona_report.json"


class StepRecorder:
	def __init__(self):
		self.steps: list[dict] = []
		self.failures: list[dict] = []
		self.persona_summaries: dict[str, list[str]] = {
			"anonymous": [],
			"customer": [],
			"expert": [],
			"admin": [],
			"super_admin": [],
		}

	def record(
		self,
		*,
		persona: str,
		scenario: str,
		step: str,
		ok: bool,
		status_code: int | None = None,
		detail: str = "",
		payload: dict | None = None,
	):
		entry = {
			"persona": persona,
			"scenario": scenario,
			"step": step,
			"ok": ok,
			"status_code": status_code,
			"detail": detail,
			"payload": payload or {},
		}
		self.steps.append(entry)
		bucket = self.persona_summaries.setdefault(persona, [])
		mark = "PASS" if ok else "FAIL"
		bucket.append(f"[{mark}] {scenario} · {step}" + (f" ({status_code})" if status_code else ""))
		if not ok:
			self.failures.append(entry)

	def assert_status(self, persona, scenario, step, response, expected, detail="", payload=None):
		codes = expected if isinstance(expected, (list, tuple, set)) else [expected]
		ok = response.status_code in codes
		self.record(
			persona=persona,
			scenario=scenario,
			step=step,
			ok=ok,
			status_code=response.status_code,
			detail=detail if ok else (detail or f"expected {codes}, body={getattr(response, 'data', None)}"),
			payload=payload
			or (
				response.data
				if isinstance(getattr(response, "data", None), dict)
				else {"data": str(getattr(response, "data", ""))[:500]}
			),
		)
		assert ok, self.failures[-1]["detail"]
		return response

	def assert_true(self, persona, scenario, step, condition, detail=""):
		self.record(
			persona=persona,
			scenario=scenario,
			step=step,
			ok=bool(condition),
			detail=detail if condition else (detail or "assertion failed"),
		)
		assert condition, detail or step

	def dump(self):
		passed = sum(1 for s in self.steps if s["ok"])
		failed = sum(1 for s in self.steps if not s["ok"])
		doc = {
			"summary": {
				"total_steps": len(self.steps),
				"passed": passed,
				"failed": failed,
				"pass_rate": round(100.0 * passed / len(self.steps), 2) if self.steps else 0,
			},
			"by_persona": {
				k: {"steps": len(v), "lines": v} for k, v in self.persona_summaries.items()
			},
			"failures": self.failures,
			"steps": self.steps,
		}
		REPORT_PATH.write_text(json.dumps(doc, indent=2, default=str), encoding="utf-8")
		return doc


def _image(name="proof.png"):
	buffer = BytesIO()
	Image.new("RGB", (40, 40), color="navy").save(buffer, format="PNG")
	return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def _client(user=None):
	client = APIClient()
	if user is not None:
		client.force_authenticate(user=user)
	return client


@pytest.fixture
def R():
	return StepRecorder()


@pytest.fixture
def world(db):
	customer = User.objects.create_user(
		email="persona.customer@example.com",
		full_name="Persona Customer",
		password="StrongPass!234",
		role=User.Role.CUSTOMER,
	)
	expert = User.objects.create_user(
		email="persona.expert@example.com",
		full_name="Persona Expert",
		password="StrongPass!234",
		role=User.Role.EXPERT,
	)
	expert2 = User.objects.create_user(
		email="persona.expert2@example.com",
		full_name="Persona Expert Two",
		password="StrongPass!234",
		role=User.Role.EXPERT,
	)
	admin = User.objects.create_user(
		email="persona.admin@example.com",
		full_name="Persona Admin",
		password="StrongPass!234",
		role=User.Role.ADMIN,
	)
	super_admin = User.objects.create_user(
		email="persona.superadmin@example.com",
		full_name="Persona Super Admin",
		password="StrongPass!234",
		role=User.Role.SUPER_ADMIN,
		can_impersonate=True,
	)
	category = Category.objects.create(name="Persona Knit", is_active=True)
	in_stock = Product.objects.create(
		category=category,
		name="Persona Cardigan",
		description="In-stock piece",
		price=Decimal("200.00"),
		stock_quantity=10,
		production_days=5,
		status=Product.ProductStatus.ACTIVE,
		is_active=True,
	)
	ProductSizeVariant.objects.create(product=in_stock, size="Medium", stock_quantity=6)
	ProductSizeVariant.objects.create(product=in_stock, size="Large", stock_quantity=4)
	mto = Product.objects.create(
		category=category,
		name="Persona MTO Shawl",
		description="Made to order",
		price=Decimal("120.00"),
		stock_quantity=0,
		production_days=14,
		status=Product.ProductStatus.OUT_OF_STOCK,
		is_active=True,
	)
	now = timezone.now()
	discount = Discount.objects.create(
		name="Persona Ten",
		percent=Decimal("10"),
		applies_to_all=True,
		starts_at=now - timedelta(days=1),
		ends_at=now + timedelta(days=30),
		is_active=True,
	)
	return {
		"customer": customer,
		"expert": expert,
		"expert2": expert2,
		"admin": admin,
		"super_admin": super_admin,
		"category": category,
		"in_stock": in_stock,
		"mto": mto,
		"discount": discount,
	}


@pytest.mark.django_db
def test_e2e_all_personas_full_matrix(world, R):
	customer = world["customer"]
	expert = world["expert"]
	expert2 = world["expert2"]
	admin = world["admin"]
	super_admin = world["super_admin"]
	in_stock = world["in_stock"]
	mto = world["mto"]
	anon = _client()
	buyer = _client(customer)
	expert_c = _client(expert)
	expert2_c = _client(expert2)
	admin_c = _client(admin)
	super_c = _client(super_admin)

	try:
		# ─── ANONYMOUS ─────────────────────────────────────────────
		sc = "public_catalog"
		R.assert_status(
			"anonymous",
			sc,
			"list_products",
			anon.get(reverse("products:products-list")),
			200,
		)
		R.assert_status(
			"anonymous",
			sc,
			"product_detail_mto",
			anon.get(reverse("products:products-detail", args=[mto.slug])),
			200,
			payload={"stock_quantity": 0},
		)
		R.assert_status(
			"anonymous",
			sc,
			"list_categories",
			anon.get(reverse("products:categories-list")),
			200,
		)
		R.assert_status(
			"anonymous",
			"auth_gates",
			"cart_requires_auth",
			anon.get(reverse("orders:cart-detail")),
			401,
		)
		R.assert_status(
			"anonymous",
			"auth_gates",
			"orders_require_auth",
			anon.get(reverse("orders:order-list")),
			401,
		)
		R.assert_status(
			"anonymous",
			"auth_gates",
			"expert_jobs_require_auth",
			anon.get(reverse("orders:expert-jobs")),
			401,
		)

		SiteContent.objects.create(
			key="persona-hero",
			section=SiteContent.Section.HOME_HERO,
			title="Persona Hero",
			body="Studio story",
			is_published=True,
		)
		FAQEntry.objects.create(
			question="What is the deposit?",
			answer="We require 50% deposit before production.",
			keywords="deposit,payment",
			is_active=True,
		)
		R.assert_status(
			"anonymous",
			"cms",
			"content_list",
			anon.get(reverse("cms:content-list")),
			200,
		)
		ask = anon.post(
			reverse("cms:assistant-ask"),
			{"question": "Tell me about the deposit"},
			format="json",
		)
		R.assert_status("anonymous", "cms", "assistant_ask", ask, 200)
		R.assert_true(
			"anonymous",
			"cms",
			"assistant_has_answer",
			bool(ask.data.get("answer")),
			detail=str(ask.data)[:300],
		)

		signup = anon.post(
			reverse("users:signup"),
			{
				"email": "persona.fresh@example.com",
				"full_name": "Fresh Persona",
				"password": "StrongPass!234",
			},
			format="json",
		)
		R.assert_status("anonymous", "auth", "signup", signup, 201)

		signin = anon.post(
			reverse("users:signin"),
			{"email": customer.email, "password": "StrongPass!234"},
			format="json",
		)
		R.assert_status("anonymous", "auth", "signin_returns_jwt", signin, 200)
		R.assert_true(
			"anonymous",
			"auth",
			"signin_has_tokens",
			"access" in signin.data and "refresh" in signin.data,
		)
		refresh = anon.post(
			reverse("users:refresh"),
			{"refresh": signin.data["refresh"]},
			format="json",
		)
		R.assert_status("anonymous", "auth", "token_refresh", refresh, 200)

		# ─── CUSTOMER ──────────────────────────────────────────────
		sc = "profile"
		prof = buyer.get(reverse("users:profile"))
		R.assert_status("customer", sc, "get_profile", prof, 200)
		R.assert_true("customer", sc, "profile_email", prof.data["email"] == customer.email)
		edit = buyer.patch(
			reverse("users:edit-profile"),
			{"full_name": "Persona Customer Updated"},
			format="multipart",
		)
		R.assert_status("customer", sc, "edit_profile", edit, [200, 202])

		sc = "wishlist_cart"
		wish = buyer.post(
			reverse("reviews:wishlist"),
			{"product_id": mto.id},
			format="json",
		)
		R.assert_status("customer", sc, "add_wishlist_mto", wish, 201)
		add1 = buyer.post(
			reverse("orders:cart-add"),
			{"product_id": in_stock.id, "quantity": 2},
			format="json",
		)
		R.assert_status("customer", sc, "cart_add_instock_qty2", add1, 201)
		add2 = buyer.post(
			reverse("orders:cart-add"),
			{"product_id": mto.id, "quantity": 1},
			format="json",
		)
		R.assert_status("customer", sc, "cart_add_mto", add2, 201)
		cart = buyer.get(reverse("orders:cart-detail"))
		R.assert_status("customer", sc, "cart_detail", cart, 200)
		R.assert_true("customer", sc, "cart_item_count_3", cart.data["item_count"] == 3)
		item_id = cart.data["items"][0]["id"]
		patched = buyer.patch(
			reverse("orders:cart-item", kwargs={"item_id": item_id}),
			{"quantity": 1},
			format="json",
		)
		R.assert_status("customer", sc, "cart_update_qty", patched, 200)

		# Rebuild known cart for checkout: clear then add 1 stock + 1 mto
		cart = buyer.get(reverse("orders:cart-detail"))
		for line in list(cart.data.get("items") or []):
			buyer.delete(reverse("orders:cart-item", kwargs={"item_id": line["id"]}))
		buyer.post(
			reverse("orders:cart-add"),
			{"product_id": in_stock.id, "quantity": 1},
			format="json",
		)
		buyer.post(
			reverse("orders:cart-add"),
			{"product_id": mto.id, "quantity": 1},
			format="json",
		)
		stock_before = Product.objects.get(pk=in_stock.id).stock_quantity

		cart_res = buyer.get(reverse("orders:cart-detail"))
		R.assert_true(
			"customer",
			"discount",
			"sale_applied_in_cart",
			all(i["discount_percent"] == "10.00" for i in cart_res.data["items"]),
			detail=str([i["discount_percent"] for i in cart_res.data["items"]]),
		)

		sc = "checkout_deposit"
		order_res = buyer.post(
			reverse("orders:order-list"),
			{
				"shipping_address": "Persona Customer — Bole",
				"notes": "Contact: persona.customer@example.com",
			},
			format="json",
		)
		R.assert_status("customer", sc, "create_order", order_res, 201)
		order_id = order_res.data["id"]
		R.assert_true(
			"customer",
			sc,
			"order_pending_payment",
			order_res.data["status"] == Order.Status.PENDING_PAYMENT,
		)
		in_stock.refresh_from_db()
		R.assert_true(
			"customer",
			sc,
			"stock_reserved_at_checkout",
			in_stock.stock_quantity == stock_before - 1,
			detail=f"before={stock_before} after={in_stock.stock_quantity}",
		)
		order_item = OrderItem.objects.get(order_id=order_id, product_id=in_stock.id)
		R.assert_true(
			"customer",
			sc,
			"stock_required_true_for_instock",
			order_item.stock_required is True and order_item.stock_taken == 1,
		)
		mto_item = OrderItem.objects.get(order_id=order_id, product_id=mto.id)
		R.assert_true(
			"customer",
			sc,
			"mto_not_stock_taken",
			mto_item.stock_required is False and mto_item.stock_taken == 0,
		)

		empty_cart = buyer.get(reverse("orders:cart-detail"))
		R.assert_true(
			"customer",
			sc,
			"cart_cleared_after_order",
			empty_cart.data["item_count"] == 0,
		)

		deposit = Decimal(order_res.data["deposit_required"])
		underpay = buyer.post(
			reverse("orders:order-payment-proof-upload", kwargs={"order_id": order_id}),
			{
				"image": _image("under.png"),
				"amount": str((deposit / 2).quantize(Decimal("0.01"))),
				"kind": "deposit",
				"note": "Too small",
			},
			format="multipart",
		)
		R.assert_status(
			"customer",
			sc,
			"deposit_below_floor_rejected",
			underpay,
			400,
		)

		upload = buyer.post(
			reverse("orders:order-payment-proof-upload", kwargs={"order_id": order_id}),
			{
				"image": _image("dep.png"),
				"amount": str(deposit),
				"kind": "deposit",
				"note": "Paid via Telebirr · Ref: PERSONA-DEP",
			},
			format="multipart",
		)
		R.assert_status("customer", sc, "upload_deposit_proof", upload, 201)
		proof_id = upload.data["id"]
		R.assert_true(
			"customer",
			sc,
			"customer_note_mapped",
			"Telebirr" in (upload.data.get("customer_note") or ""),
		)

		# Replace / second pending while submitted
		upload2 = buyer.post(
			reverse("orders:order-payment-proof-upload", kwargs={"order_id": order_id}),
			{
				"image": _image("dep2.png"),
				"amount": "1.00",
				"kind": "deposit",
				"note": "Top-up while pending",
			},
			format="multipart",
		)
		# May succeed as shortfall covered by first pending, or be constrained — record truth
		R.record(
			persona="customer",
			scenario=sc,
			step="second_pending_proof_while_submitted",
			ok=upload2.status_code in (201, 400),
			status_code=upload2.status_code,
			detail="allowed or rejected depending on pending coverage",
			payload={"data": str(upload2.data)[:400]},
		)

		sc = "messaging"
		thread = buyer.post(
			reverse("messaging:conversation-list"),
			{"subject": f"Order #{order_id}", "body": "Please check my deposit."},
			format="json",
		)
		R.assert_status("customer", sc, "start_conversation", thread, 201)
		conversation_id = thread.data["id"]

		# ─── ADMIN: reject then approve, users, analytics ───────────
		sc = "payment_review"
		# Reject a pending if second proof exists; else reject/recreate flow on first
		reject_target = upload2.data["id"] if upload2.status_code == 201 else proof_id
		rejected = admin_c.post(
			reverse("orders:order-payment-proof-review", kwargs={"proof_id": reject_target}),
			{"approve": False, "admin_note": "Blurry screenshot"},
			format="json",
		)
		R.assert_status("admin", sc, "reject_proof", rejected, 200)

		# Ensure a good deposit is pending
		order = Order.objects.get(pk=order_id)
		if not order.has_minimum_deposit:
			# If we rejected the only covering proof, re-upload
			from orders.models import PaymentProof

			pending_ok = order.payment_proofs.filter(
				status=PaymentProof.VerificationStatus.PENDING
			).exists()
			if not pending_ok:
				reup = buyer.post(
					reverse("orders:order-payment-proof-upload", kwargs={"order_id": order_id}),
					{
						"image": _image("dep3.png"),
						"amount": str(deposit),
						"kind": "deposit",
						"note": "Paid via Telebirr · Ref: PERSONA-DEP-2",
					},
					format="multipart",
				)
				R.assert_status("customer", "checkout_deposit", "reupload_after_reject", reup, 201)
				proof_id = reup.data["id"]
			elif reject_target == proof_id:
				reup = buyer.post(
					reverse("orders:order-payment-proof-upload", kwargs={"order_id": order_id}),
					{
						"image": _image("dep3.png"),
						"amount": str(deposit),
						"kind": "deposit",
						"note": "Paid via Telebirr · Ref: PERSONA-DEP-2",
					},
					format="multipart",
				)
				R.assert_status("customer", "checkout_deposit", "reupload_after_reject", reup, 201)
				proof_id = reup.data["id"]

		approved = admin_c.post(
			reverse("orders:order-payment-proof-review", kwargs={"proof_id": proof_id}),
			{"approve": True, "admin_note": "Matched"},
			format="json",
		)
		R.assert_status("admin", sc, "approve_deposit", approved, 200)

		# Approve any leftover pending proofs so remaining balance math stays clean
		from orders.models import PaymentProof

		for p in PaymentProof.objects.filter(
			order_id=order_id, status=PaymentProof.VerificationStatus.PENDING
		):
			admin_c.post(
				reverse("orders:order-payment-proof-review", kwargs={"proof_id": p.id}),
				{"approve": True},
				format="json",
			)

		order_detail = buyer.get(reverse("orders:order-detail", kwargs={"pk": order_id}))
		R.assert_status("customer", "checkout_deposit", "order_after_deposit", order_detail, 200)
		R.assert_true(
			"customer",
			"checkout_deposit",
			"has_minimum_deposit",
			order_detail.data["has_minimum_deposit"] is True,
		)

		sc = "admin_ops"
		users = admin_c.get(reverse("users:manage-list"))
		R.assert_status("admin", sc, "list_users", users, 200)
		experts = admin_c.get(reverse("users:manage-list") + "?role=expert")
		R.assert_status("admin", sc, "list_experts", experts, 200)
		analytics = admin_c.get(reverse("cms:analytics"), {"range": "monthly"})
		R.assert_status("admin", sc, "analytics_monthly", analytics, 200)
		reply = admin_c.post(
			reverse("messaging:conversation-messages", kwargs={"pk": conversation_id}),
			{"body": "Deposit verified — assigning expert."},
			format="json",
		)
		R.assert_status("admin", "messaging", "admin_reply", reply, 201)

		# Customer cannot access admin endpoints
		R.assert_status(
			"customer",
			"auth_gates",
			"customer_blocked_from_analytics",
			buyer.get(reverse("cms:analytics")),
			[401, 403],
		)
		R.assert_status(
			"customer",
			"auth_gates",
			"customer_blocked_from_expert_jobs",
			buyer.get(reverse("orders:expert-jobs")),
			[401, 403],
		)

		# ─── EXPERT queue / start / complete (item-level) ──────────
		sc = "assign_queue"
		item_id = order_detail.data["items"][0]["id"]
		assign = admin_c.post(
			reverse("orders:assign-item-expert", kwargs={"item_id": item_id}),
			{"expert_id": expert.id},
			format="json",
		)
		R.assert_status("admin", sc, "assign_expert", assign, 200)
		R.assert_true(
			"admin",
			sc,
			"queue_entered",
			assign.data.get("queue_entered_at") is not None
			and assign.data.get("queue_position") == 1,
			detail=str(assign.data)[:400],
		)
		workload = admin_c.get(reverse("orders:experts-workload"))
		R.assert_status("admin", sc, "experts_workload", workload, 200)

		# Wrong expert cannot start
		blocked_other = expert2_c.post(
			reverse("orders:expert-item-start", kwargs={"item_id": item_id}),
			{"days": 5},
			format="json",
		)
		R.assert_status(
			"expert",
			"desk_permissions",
			"other_expert_cannot_start",
			blocked_other,
			[403, 400],
		)

		jobs = expert_c.get(reverse("orders:expert-jobs"))
		R.assert_status("expert", "desk", "list_jobs", jobs, 200)
		job_ids = {j["id"] for j in jobs.data}
		R.assert_true("expert", "desk", "sees_assigned_job", item_id in job_ids)

		start = expert_c.post(
			reverse("orders:expert-item-start", kwargs={"item_id": item_id}),
			{"days": 7},
			format="json",
		)
		R.assert_status("expert", "desk", "start_job", start, 200)
		R.assert_true(
			"expert",
			"desk",
			"in_progress_status",
			start.data.get("production_status") == "in_progress",
			detail=str(start.data)[:400],
		)
		started_at = start.data.get("expert_started_at")
		update_days = expert_c.post(
			reverse("orders:expert-item-start", kwargs={"item_id": item_id}),
			{"days": 9},
			format="json",
		)
		R.assert_status("expert", "desk", "update_days_preserves_start", update_days, 200)
		R.assert_true(
			"expert",
			"desk",
			"start_clock_unchanged",
			update_days.data.get("expert_started_at") == started_at,
		)

		done = expert_c.post(
			reverse("orders:expert-item-complete", kwargs={"item_id": item_id}),
			{},
			format="json",
		)
		R.assert_status("expert", "desk", "complete_job", done, 200)

		# The order is delivered only once every line is finished.
		other_item_ids = [
			row["id"] for row in order_detail.data["items"] if row["id"] != item_id
		]
		if other_item_ids:
			partial = buyer.get(reverse("orders:order-detail", kwargs={"pk": order_id}))
			R.assert_true(
				"expert",
				"desk",
				"not_delivered_with_open_lines",
				partial.data.get("status") == Order.Status.IN_PROGRESS,
				detail=str(partial.data.get("status")),
			)
		for other_id in other_item_ids:
			admin_c.post(
				reverse("orders:assign-item-expert", kwargs={"item_id": other_id}),
				{"expert_id": expert.id},
				format="json",
			)
			expert_c.post(
				reverse("orders:expert-item-start", kwargs={"item_id": other_id}),
				{"days": 3},
				format="json",
			)
			expert_c.post(
				reverse("orders:expert-item-complete", kwargs={"item_id": other_id}),
				{},
				format="json",
			)

		order_after = buyer.get(reverse("orders:order-detail", kwargs={"pk": order_id}))
		R.assert_true(
			"expert",
			"desk",
			"delivered_after_complete",
			order_after.data.get("status")
			in {Order.Status.DELIVERED, Order.Status.COMPLETED},
			detail=str(order_after.data.get("status")),
		)

		# Remaining payment → completed
		remaining = Decimal(order_after.data["remaining_amount"])
		if remaining > 0:
			rem = buyer.post(
				reverse("orders:order-payment-proof-upload", kwargs={"order_id": order_id}),
				{
					"image": _image("bal.png"),
					"amount": str(remaining),
					"kind": "remaining",
					"note": "Paid via CBE · Ref: PERSONA-BAL",
				},
				format="multipart",
			)
			R.assert_status("customer", "remaining_pay", "upload_balance", rem, 201)
			rem_ok = admin_c.post(
				reverse(
					"orders:order-payment-proof-review",
					kwargs={"proof_id": rem.data["id"]},
				),
				{"approve": True},
				format="json",
			)
			R.assert_status("admin", "remaining_pay", "approve_balance", rem_ok, 200)

		final = buyer.get(reverse("orders:order-detail", kwargs={"pk": order_id}))
		R.assert_status("customer", "remaining_pay", "final_order", final, 200)
		if Decimal(final.data["remaining_amount"]) == 0:
			R.assert_true(
				"customer",
				"remaining_pay",
				"order_completed",
				final.data["status"] == Order.Status.COMPLETED,
			)
			review = buyer.post(
				reverse("reviews:review-list"),
				{
					"product": in_stock.id,
					"order": order_id,
					"rating": 5,
					"comment": "Excellent craft.",
				},
				format="json",
			)
			R.assert_status("customer", "reviews", "create_review", review, 201)
			mod = admin_c.post(
				reverse("reviews:review-moderate", kwargs={"pk": review.data["id"]}),
				{"is_approved": True},
				format="json",
			)
			R.assert_status("admin", "reviews", "approve_review", mod, 200)

		notes = buyer.get(reverse("notifications:notification-list"))
		R.assert_status("customer", "notifications", "list", notes, 200)
		tg = buyer.get(reverse("notifications:telegram-link"))
		R.assert_status("customer", "notifications", "telegram_link", tg, 200)

		# ─── CANCEL + STOCK RESTORE ────────────────────────────────
		sc = "cancel_restores_stock"
		buyer.post(
			reverse("orders:cart-add"),
			{"product_id": in_stock.id, "quantity": 1},
			format="json",
		)
		before = Product.objects.get(pk=in_stock.id).stock_quantity
		c_order = buyer.post(
			reverse("orders:order-list"),
			{"shipping_address": "Cancel lane", "notes": ""},
			format="json",
		)
		R.assert_status("customer", sc, "create_order_for_cancel", c_order, 201)
		in_stock.refresh_from_db()
		R.assert_true(
			"customer",
			sc,
			"reserved_on_create",
			in_stock.stock_quantity == before - 1,
		)
		cancelled = admin_c.post(
			reverse("orders:order-status", kwargs={"order_id": c_order.data["id"]}),
			{"status": "cancelled"},
			format="json",
		)
		R.assert_status("admin", sc, "cancel_order", cancelled, 200)
		in_stock.refresh_from_db()
		R.assert_true(
			"customer",
			sc,
			"stock_restored",
			in_stock.stock_quantity == before,
			detail=f"expected {before} got {in_stock.stock_quantity}",
		)

		# ─── ASSIGN BEFORE DEPOSIT GATE ────────────────────────────
		sc = "assign_before_deposit"
		buyer.post(
			reverse("orders:cart-add"),
			{"product_id": mto.id, "quantity": 1},
			format="json",
		)
		wait = buyer.post(
			reverse("orders:order-list"),
			{"shipping_address": "Wait deposit", "notes": ""},
			format="json",
		)
		R.assert_status("customer", sc, "create_unpaid_order", wait, 201)
		wait_id = wait.data["id"]
		wait_item_id = wait.data["items"][0]["id"]
		early = admin_c.post(
			reverse("orders:assign-item-expert", kwargs={"item_id": wait_item_id}),
			{"expert_id": expert.id},
			format="json",
		)
		R.assert_status("admin", sc, "assign_before_deposit", early, 200)
		R.assert_true(
			"admin",
			sc,
			"not_in_queue_yet",
			early.data.get("queue_entered_at") is None,
		)
		blocked = expert_c.post(
			reverse("orders:expert-item-start", kwargs={"item_id": wait_item_id}),
			{"days": 4},
			format="json",
		)
		R.assert_status("expert", sc, "cannot_start_unpaid", blocked, 400)

		# ─── CUSTOM ORDER JOURNEY ──────────────────────────────────
		sc = "custom_order"
		created = buyer.post(
			reverse("orders:custom-order-list"),
			{
				"description": "Custom terracotta balloon sleeve",
				"reference_image": _image("ref.png"),
			},
			format="multipart",
		)
		R.assert_status("customer", sc, "create_custom", created, 201)
		custom_id = created.data["id"]
		R.assert_true("customer", sc, "custom_has_id", bool(custom_id))

		# Reject path then approve another
		reject_co = admin_c.post(
			reverse("orders:custom-order-decision", kwargs={"pk": custom_id}),
			{"approve": False, "admin_note": "Not feasible"},
			format="json",
		)
		R.assert_status("admin", sc, "reject_custom", reject_co, 200)

		created2 = buyer.post(
			reverse("orders:custom-order-list"),
			{
				"description": "Custom olive cardigan with pockets",
				"reference_image": _image("ref2.png"),
			},
			format="multipart",
		)
		R.assert_status("customer", sc, "create_custom_2", created2, 201)
		custom_id = created2.data["id"]
		decision = admin_c.post(
			reverse("orders:custom-order-decision", kwargs={"pk": custom_id}),
			{"approve": True, "quoted_price": "500.00", "admin_note": "OK"},
			format="json",
		)
		R.assert_status("admin", sc, "approve_quote", decision, 200)
		confirm = buyer.post(
			reverse("orders:custom-order-confirm", kwargs={"pk": custom_id}),
			{},
		)
		R.assert_status("customer", sc, "confirm_quote", confirm, 200)
		detail = buyer.get(reverse("orders:custom-order-detail", kwargs={"pk": custom_id}))
		cdep = Decimal(detail.data["deposit_required"])
		cproof = buyer.post(
			reverse("orders:custom-order-payment-upload", kwargs={"pk": custom_id}),
			{
				"image": _image("cdep.png"),
				"amount": str(cdep),
				"note": "Paid via Telebirr · Ref: CUSTOM-P",
			},
			format="multipart",
		)
		R.assert_status("customer", sc, "custom_deposit_upload", cproof, 201)
		crev = admin_c.post(
			reverse(
				"orders:custom-order-payment-review",
				kwargs={"proof_id": cproof.data["id"]},
			),
			{"approve": True},
			format="json",
		)
		R.assert_status("admin", sc, "custom_deposit_approve", crev, 200)
		R.assert_true(
			"admin",
			sc,
			"custom_in_progress_after_deposit",
			crev.data.get("status") == CustomOrder.Status.IN_PROGRESS,
		)
		# Incomplete complete should fail
		bad_complete = admin_c.post(
			reverse("orders:custom-order-status", kwargs={"pk": custom_id}),
			{"status": "completed"},
			format="json",
		)
		R.assert_status("admin", sc, "complete_without_full_pay_blocked", bad_complete, 400)
		rem = Decimal(
			buyer.get(reverse("orders:custom-order-detail", kwargs={"pk": custom_id})).data[
				"remaining_amount"
			]
		)
		cbal = buyer.post(
			reverse("orders:custom-order-payment-upload", kwargs={"pk": custom_id}),
			{
				"image": _image("cbal.png"),
				"amount": str(rem),
				"note": "Paid via CBE · Ref: CUSTOM-BAL",
			},
			format="multipart",
		)
		R.assert_status("customer", sc, "custom_balance_upload", cbal, 201)
		admin_c.post(
			reverse(
				"orders:custom-order-payment-review",
				kwargs={"proof_id": cbal.data["id"]},
			),
			{"approve": True},
			format="json",
		)
		finish = admin_c.post(
			reverse("orders:custom-order-status", kwargs={"pk": custom_id}),
			{"status": "completed"},
			format="json",
		)
		R.assert_status("admin", sc, "custom_completed", finish, 200)

		# ─── SUPER ADMIN IMPERSONATION ────────────────────────────
		sc = "impersonation"
		imp_admin = super_c.post(
			reverse("users:impersonate"),
			{"target_email": admin.email},
			format="json",
		)
		R.assert_status(
			"super_admin",
			sc,
			"cannot_impersonate_admin",
			imp_admin,
			403,
		)
		imp_ok = super_c.post(
			reverse("users:impersonate"),
			{"target_email": customer.email},
			format="json",
		)
		R.assert_status("super_admin", sc, "impersonate_customer", imp_ok, 200)
		R.assert_true(
			"super_admin",
			sc,
			"impersonate_returns_tokens",
			"access" in imp_ok.data and "impersonating" in imp_ok.data,
		)

		# ─── DISCOUNT GUARDS: no free sales ────────────────────────
		sc = "discount_guards"
		now = timezone.now()
		free = admin_c.post(
			reverse("discounts:discount-list"),
			{
				"name": "Free forever",
				"percent": "100",
				"applies_to_all": True,
				"starts_at": now.isoformat(),
				"ends_at": (now + timedelta(days=1)).isoformat(),
			},
			format="json",
		)
		R.assert_status("admin", sc, "100pct_sale_rejected", free, 400)

		# Expert cannot hit admin analytics
		R.assert_status(
			"expert",
			"auth_gates",
			"expert_blocked_from_analytics",
			expert_c.get(reverse("cms:analytics")),
			[401, 403],
		)

		# Change password happy path for customer
		sc = "password"
		pw = buyer.post(
			reverse("users:change-password"),
			{
				"old_password": "StrongPass!234",
				"new_password": "StrongPass!234",
			},
			format="json",
		)
		# Same password may be rejected or accepted depending on validators
		R.record(
			persona="customer",
			scenario=sc,
			step="change_password_same_value",
			ok=pw.status_code in (200, 400),
			status_code=pw.status_code,
			detail=str(pw.data)[:300],
		)

	finally:
		doc = R.dump()
		print("\n===== E2E PERSONA REPORT SUMMARY =====")
		print(json.dumps(doc["summary"], indent=2))
		print(f"Report written to: {REPORT_PATH}")
		if doc["failures"]:
			print(f"FAILURES ({len(doc['failures'])}):")
			for f in doc["failures"]:
				print(f" - [{f['persona']}] {f['scenario']} · {f['step']}: {f['detail'][:200]}")

	assert not R.failures, f"{len(R.failures)} E2E step(s) failed — see {REPORT_PATH}"
