import logging
import uuid
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import models, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from products.permissions import ADMIN_ROLES, IsAdminOrSuperAdmin, IsExpertOrAdmin

from .models import (
	CartItem,
	CustomOrder,
	CustomOrderPaymentProof,
	Order,
	OrderItem,
	PaymentProof,
)
from config.serializers import EmptySerializer

from .serializers import (
	AddToCartSerializer,
	AdminCreateOrderSerializer,
	AdminOrderStatusSerializer,
	AdminPaymentSerializer,
	AssignExpertSerializer,
	CartItemSerializer,
	CartSerializer,
	CreateOrderSerializer,
	CustomOrderCreateSerializer,
	CustomOrderDecisionSerializer,
	CustomOrderPaymentProofCreateSerializer,
	CustomOrderPaymentProofSerializer,
	CustomOrderQuoteSerializer,
	CustomOrderSerializer,
	CustomOrderStatusSerializer,
	ExpertFeeSerializer,
	ExpertJobSerializer,
	ExpertPayoutSerializer,
	ExpertStartSerializer,
	MarkExpertPaidSerializer,
	MarkExpertUnpaidSerializer,
	ExpertWorkloadSerializer,
	OrderItemSerializer,
	OrderSerializer,
	PaymentProofCreateSerializer,
	PaymentProofReviewSerializer,
	PaymentProofSerializer,
	UpdateCartItemSerializer,
)

User = get_user_model()
logger = logging.getLogger(__name__)
from .services import (
	_assert_quantity_against_stock,
	_get_shoppable_product,
	apply_payment_proof_decision,
	assert_custom_order_transition,
	assert_order_transition,
	cancel_order,
	complete_order_if_paid,
	create_admin_order,
	get_or_create_cart,
	mark_order_delivered,
	record_admin_payment,
	transition_order_to_in_progress,
)


def _notify_safe(event, **payload):
	try:
		from notifications.services import dispatch_event

		dispatch_event(event, **payload)
	except Exception:
		# Notifications are best-effort; commerce APIs must not fail if missing.
		logger.exception("Notification dispatch failed for %s", event)


class CartDetailView(APIView):
	@extend_schema(responses=CartSerializer)
	def get(self, request):
		cart = get_or_create_cart(request.user)
		return Response(CartSerializer(cart, context={"request": request}).data)


class CartAddItemView(APIView):
	@extend_schema(request=AddToCartSerializer, responses=CartSerializer)
	def post(self, request):
		serializer = AddToCartSerializer(data=request.data, context={"request": request})
		serializer.is_valid(raise_exception=True)
		item = serializer.save()
		cart = get_or_create_cart(request.user)
		ctx = {"request": request}
		return Response(
			{
				"item": CartItemSerializer(item, context=ctx).data,
				"cart": CartSerializer(cart, context=ctx).data,
			},
			status=status.HTTP_201_CREATED,
		)


class CartItemDetailView(APIView):
	@extend_schema(request=UpdateCartItemSerializer, responses=CartSerializer)
	def patch(self, request, item_id):
		from .services import _assert_quantity_against_stock

		cart = get_or_create_cart(request.user)
		item = get_object_or_404(CartItem.objects.select_related("product"), pk=item_id, cart=cart)
		serializer = UpdateCartItemSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		quantity = serializer.validated_data["quantity"]
		_get_shoppable_product(item.product_id)
		_assert_quantity_against_stock(item.product, quantity, size=item.size or "")
		item.quantity = quantity
		item.save(update_fields=["quantity", "updated_at"])
		ctx = {"request": request}
		return Response(
			{
				"item": CartItemSerializer(item, context=ctx).data,
				"cart": CartSerializer(cart, context=ctx).data,
			}
		)

	@extend_schema(responses=CartSerializer)
	def delete(self, request, item_id):
		cart = get_or_create_cart(request.user)
		item = get_object_or_404(CartItem, pk=item_id, cart=cart)
		item.delete()
		return Response(CartSerializer(cart, context={"request": request}).data)


class OrderListCreateView(generics.ListCreateAPIView):
	def get_serializer_class(self):
		if self.request.method == "POST":
			return CreateOrderSerializer
		return OrderSerializer

	def get_queryset(self):
		user = self.request.user
		qs = Order.objects.select_related("user", "placed_by").prefetch_related(
			"items__assigned_expert",
			"items__product",
			"payment_proofs",
		)
		if getattr(user, "role", None) in ADMIN_ROLES:
			status_filter = self.request.query_params.get("status")
			if status_filter:
				qs = qs.filter(status=status_filter)
			return qs
		return qs.filter(user=user)

	def create(self, request, *args, **kwargs):
		serializer = CreateOrderSerializer(data=request.data, context={"request": request})
		serializer.is_valid(raise_exception=True)
		order = serializer.save()
		_notify_safe("order_placed", user=request.user, order=order)
		return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


def _resolve_admin_order_customer(data):
	from users.models import PLACEHOLDER_EMAIL_DOMAIN

	customer_id = data.get("customer_id")
	if customer_id is not None:
		customer = User.objects.filter(pk=customer_id, is_active=True).first()
		if customer is None:
			raise ValidationError({"customer_id": "Customer not found."})
		return customer

	new = data["new_customer"]
	email = (new.get("email") or "").strip().lower()
	if email:
		if User.objects.filter(email__iexact=email).exists():
			raise ValidationError(
				{"new_customer": {"email": "A user with this email already exists. Select them instead."}}
			)
	else:
		email = f"guest-{uuid.uuid4().hex[:12]}@{PLACEHOLDER_EMAIL_DOMAIN}"
	return User.objects.create_user(
		email=email,
		password=None,
		full_name=new["full_name"].strip(),
		phone=(new.get("phone") or "").strip(),
		role=User.Role.CUSTOMER,
	)


class AdminCreateOrderView(APIView):
	"""Admin enters an order on a customer's behalf (phone, social, walk-in)."""

	permission_classes = [IsAdminOrSuperAdmin]

	@extend_schema(request=AdminCreateOrderSerializer, responses=OrderSerializer)
	def post(self, request):
		serializer = AdminCreateOrderSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		data = serializer.validated_data
		with transaction.atomic():
			customer = _resolve_admin_order_customer(data)
			order = create_admin_order(
				customer,
				data["items"],
				placed_by=request.user,
				channel=data["channel"],
				shipping_address=data.get("shipping_address", ""),
				notes=data.get("notes", ""),
				payment=data.get("payment"),
			)
		_notify_safe("order_placed", user=customer, order=order)
		if order.amount_paid > 0:
			_notify_safe("payment_verified", user=customer, order=order)
			if order.status != Order.Status.PENDING_PAYMENT:
				_notify_safe("order_status_updated", user=customer, order=order)
		return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class AdminRecordPaymentView(APIView):
	"""Record money the shop already received (cash, transfer...) on an order."""

	permission_classes = [IsAdminOrSuperAdmin]

	@extend_schema(request=AdminPaymentSerializer, responses=OrderSerializer)
	def post(self, request, order_id):
		order = get_object_or_404(Order, pk=order_id)
		serializer = AdminPaymentSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		data = serializer.validated_data
		previous_status = order.status
		record_admin_payment(
			order,
			amount=data["amount"],
			method=data["method"],
			note=data.get("note", ""),
			admin=request.user,
		)
		order.refresh_from_db()
		_notify_safe("payment_verified", user=order.user, order=order)
		if order.status != previous_status:
			_notify_safe("order_status_updated", user=order.user, order=order)
		return Response(OrderSerializer(order).data)


class OrderDetailView(generics.RetrieveAPIView):
	serializer_class = OrderSerializer

	def get_queryset(self):
		user = self.request.user
		qs = Order.objects.prefetch_related("items", "payment_proofs")
		if getattr(user, "role", None) in ADMIN_ROLES:
			return qs
		if getattr(user, "role", None) == "expert":
			return qs.filter(items__assigned_expert=user).distinct()
		return qs.filter(user=user)


class ExpertJobListView(generics.ListAPIView):
	serializer_class = ExpertJobSerializer
	permission_classes = [IsExpertOrAdmin]

	def get_queryset(self):
		user = self.request.user
		qs = OrderItem.objects.select_related(
			"order", "assigned_expert", "product"
		).exclude(order__status=Order.Status.CANCELLED)
		if getattr(user, "role", None) in ADMIN_ROLES:
			expert_id = self.request.query_params.get("expert_id")
			if expert_id:
				qs = qs.filter(assigned_expert_id=expert_id)
			qs = qs.exclude(assigned_expert__isnull=True)
		else:
			qs = qs.filter(assigned_expert=user)
		return qs.order_by(
			models.F("queue_position").asc(nulls_last=True),
			"queue_entered_at",
			"order__created_at",
			"id",
		)


class ExpertWorkloadListView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def get(self, request):
		from .queue import experts_workload

		return Response(ExpertWorkloadSerializer(experts_workload(), many=True).data)


class AssignExpertView(APIView):
	"""Deprecated order-level assign — use items/<id>/assign-expert/."""

	permission_classes = [IsAdminOrSuperAdmin]

	def post(self, request, order_id):
		return Response(
			{"detail": "Use POST /orders/items/<item_id>/assign-expert/ instead."},
			status=status.HTTP_410_GONE,
		)


class AssignItemExpertView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def post(self, request, item_id):
		from .queue import maybe_enter_queue, recompute_expert_queue

		item = get_object_or_404(
			OrderItem.objects.select_related("order"), pk=item_id
		)
		order = item.order
		if order.status in {
			Order.Status.DELIVERED,
			Order.Status.COMPLETED,
			Order.Status.CANCELLED,
		} or item.expert_completed_at is not None:
			raise ValidationError(
				{"status": "Cannot assign an expert to a finished or cancelled line."}
			)
		serializer = AssignExpertSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		expert = get_object_or_404(
			User, pk=serializer.validated_data["expert_id"], role="expert"
		)
		old_expert_id = item.assigned_expert_id
		same_expert = old_expert_id == expert.id

		item.assigned_expert = expert
		if not same_expert or item.assigned_at is None:
			item.assigned_at = timezone.now()

		update_fields = ["assigned_expert", "assigned_at"]
		if "expert_fee" in serializer.validated_data:
			item.expert_fee = serializer.validated_data["expert_fee"]
			update_fields.append("expert_fee")
		if not same_expert:
			item.queue_entered_at = None
			item.queue_position = None
			item.estimated_ready_at = None
			item.expert_started_at = None
			item.expert_completed_at = None
			item.production_days_override = None
			update_fields.extend(
				[
					"queue_entered_at",
					"queue_position",
					"estimated_ready_at",
					"expert_started_at",
					"expert_completed_at",
					"production_days_override",
				]
			)

		item.save(update_fields=list(dict.fromkeys(update_fields)))
		maybe_enter_queue(item)
		if old_expert_id and old_expert_id != expert.id:
			recompute_expert_queue(old_expert_id)
		recompute_expert_queue(expert.id)
		item.refresh_from_db()
		return Response(OrderItemSerializer(item, context={"request": request}).data)


class ExpertFeeView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def patch(self, request, item_id):
		from .payouts import set_expert_fee

		item = get_object_or_404(OrderItem.objects.select_related("order"), pk=item_id)
		serializer = ExpertFeeSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		set_expert_fee(item, serializer.validated_data["expert_fee"])
		return Response(OrderItemSerializer(item, context={"request": request}).data)


class ExpertPayoutListView(APIView):
	"""Admins see every expert's ledger (optionally one expert); experts see their own."""

	permission_classes = [IsExpertOrAdmin]

	def get(self, request):
		from .payouts import filter_by_status, payout_queryset, summarize

		is_admin = getattr(request.user, "role", None) in ADMIN_ROLES
		expert_id = request.query_params.get("expert_id") if is_admin else request.user.id
		if expert_id is not None and not str(expert_id).isdigit():
			raise ValidationError({"expert_id": "Must be an integer."})
		base = list(payout_queryset(expert_id))
		overall, experts = summarize(base)
		status_filter = request.query_params.get("status") or ""
		lines = filter_by_status(payout_queryset(expert_id), status_filter).order_by(
			models.F("expert_paid_at").desc(nulls_first=True),
			models.F("expert_completed_at").desc(nulls_last=True),
			"-assigned_at",
		)
		data = {
			"summary": overall,
			"results": ExpertPayoutSerializer(lines, many=True).data,
		}
		if is_admin:
			data["experts"] = experts
		return Response(data)


class ExpertPayoutMarkPaidView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def post(self, request):
		from .payouts import mark_paid

		serializer = MarkExpertPaidSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		items = mark_paid(
			serializer.validated_data["item_ids"],
			admin=request.user,
			method=serializer.validated_data["method"],
			note=serializer.validated_data["note"],
		)
		return Response(ExpertPayoutSerializer(items, many=True).data)


class ExpertPayoutMarkUnpaidView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def post(self, request):
		from .payouts import mark_unpaid

		serializer = MarkExpertUnpaidSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		return Response({"updated": mark_unpaid(serializer.validated_data["item_ids"])})


class ExpertStartView(APIView):
	"""Deprecated order-level start — use items/<id>/expert/start/."""

	permission_classes = [IsExpertOrAdmin]

	def post(self, request, order_id):
		return Response(
			{"detail": "Use POST /orders/items/<item_id>/expert/start/ instead."},
			status=status.HTTP_410_GONE,
		)


class ExpertCompleteView(APIView):
	"""Deprecated order-level complete — use items/<id>/expert/complete/."""

	permission_classes = [IsExpertOrAdmin]

	def post(self, request, order_id):
		return Response(
			{"detail": "Use POST /orders/items/<item_id>/expert/complete/ instead."},
			status=status.HTTP_410_GONE,
		)


class ExpertItemStartView(APIView):
	permission_classes = [IsExpertOrAdmin]

	def post(self, request, item_id):
		from .queue import maybe_enter_queue, recompute_expert_queue
		from django.db import transaction

		serializer = ExpertStartSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		days = serializer.validated_data["days"]
		item_was_started = False
		order_status_before = None

		with transaction.atomic():
			item = (
				OrderItem.objects.select_for_update()
				.select_related("order")
				.filter(pk=item_id)
				.first()
			)
			if item is None:
				raise ValidationError({"detail": "Order item not found."})
			order = Order.objects.select_for_update().get(pk=item.order_id)
			item_was_started = item.expert_started_at is not None
			order_status_before = order.status
			user = request.user
			if item.assigned_expert_id is None:
				raise ValidationError(
					{"assigned_expert": "Assign an expert before starting production."}
				)
			if getattr(user, "role", None) == "expert" and item.assigned_expert_id != user.id:
				raise PermissionDenied("This job is not assigned to you.")
			if not order.has_minimum_deposit:
				raise ValidationError(
					{"amount_paid": "At least 50% deposit must be paid before production."}
				)
			if order.status not in {
				Order.Status.PAYMENT_VERIFIED,
				Order.Status.IN_PROGRESS,
			}:
				raise ValidationError(
					{"status": "Production can only start once payment is verified."}
				)
			if item.expert_completed_at is not None or order.status in {
				Order.Status.DELIVERED,
				Order.Status.COMPLETED,
				Order.Status.CANCELLED,
			}:
				raise ValidationError({"status": "This job is already finished or cancelled."})

			if order.status == Order.Status.PAYMENT_VERIFIED:
				order = transition_order_to_in_progress(order)

			item.estimated_completion_days = days
			item.production_days_override = days
			if item.expert_started_at is None:
				item.expert_started_at = timezone.now()
			item.save(
				update_fields=[
					"estimated_completion_days",
					"production_days_override",
					"expert_started_at",
				]
			)
			maybe_enter_queue(item)
			if item.assigned_expert_id:
				recompute_expert_queue(item.assigned_expert_id)
		item.refresh_from_db()
		order = item.order
		if not item_was_started:
			_notify_safe(
				"item_production_started",
				user=order.user,
				order=order,
				item=item,
			)
		if order.status != order_status_before:
			_notify_safe("order_status_updated", user=order.user, order=order)
		return Response(OrderItemSerializer(item).data)


class ExpertItemCompleteView(APIView):
	permission_classes = [IsExpertOrAdmin]

	def post(self, request, item_id):
		EmptySerializer(data=request.data or {}).is_valid(raise_exception=True)
		from .queue import leave_expert_queue, recompute_expert_queue
		from django.db import transaction

		order_status_before = None
		with transaction.atomic():
			item = (
				OrderItem.objects.select_for_update()
				.select_related("order")
				.filter(pk=item_id)
				.first()
			)
			if item is None:
				raise ValidationError({"detail": "Order item not found."})
			order = Order.objects.select_for_update().get(pk=item.order_id)
			order_status_before = order.status
			user = request.user
			if getattr(user, "role", None) == "expert" and item.assigned_expert_id != user.id:
				raise PermissionDenied("This job is not assigned to you.")
			if item.expert_completed_at is not None or order.status in {
				Order.Status.DELIVERED,
				Order.Status.COMPLETED,
				Order.Status.CANCELLED,
			}:
				raise ValidationError({"status": "This job is already finished or cancelled."})
			if not item.expert_started_at:
				raise ValidationError({"detail": "Start the job before completing it."})
			if order.status != Order.Status.IN_PROGRESS:
				raise ValidationError(
					{"status": "Only in-progress jobs can be marked finished by the expert."}
				)
			expert_id = item.assigned_expert_id
			item.expert_completed_at = timezone.now()
			item.save(update_fields=["expert_completed_at"])
			leave_expert_queue(item)
			if expert_id:
				recompute_expert_queue(expert_id)

			# Deliver only when every line on the order is finished.
			order.refresh_from_db()
			if order.all_items_completed:
				assert_order_transition(order, Order.Status.DELIVERED)
				order.status = Order.Status.DELIVERED
				order.save(update_fields=["status", "updated_at"])
				if order.is_fully_paid:
					complete_order_if_paid(order)
		item.refresh_from_db()
		order = item.order
		_notify_safe(
			"item_production_completed",
			user=order.user,
			order=order,
			item=item,
		)
		if order.status != order_status_before:
			_notify_safe("order_status_updated", user=order.user, order=order)
		return Response(OrderItemSerializer(item).data)


class OrderPaymentProofUploadView(APIView):
	parser_classes = [MultiPartParser, FormParser]

	def post(self, request, order_id):
		order = get_object_or_404(Order, pk=order_id)
		if order.user_id != request.user.id and getattr(request.user, "role", None) not in ADMIN_ROLES:
			raise PermissionDenied("You can only upload proof for your own orders.")

		if order.status not in {
			Order.Status.PENDING_PAYMENT,
			Order.Status.PAYMENT_SUBMITTED,
			Order.Status.PAYMENT_VERIFIED,
			Order.Status.IN_PROGRESS,
			Order.Status.DELIVERED,
		}:
			raise ValidationError(
				{"status": "Payment proof cannot be uploaded in the current order status."}
			)

		serializer = PaymentProofCreateSerializer(
			data=request.data,
			context={"request": request, "order": order},
		)
		serializer.is_valid(raise_exception=True)
		proof = serializer.save(order=order, uploaded_by=request.user)

		if order.status == Order.Status.PENDING_PAYMENT:
			assert_order_transition(order, Order.Status.PAYMENT_SUBMITTED)
			order.status = Order.Status.PAYMENT_SUBMITTED
			order.save(update_fields=["status", "updated_at"])

		_notify_safe("payment_proof_uploaded", user=order.user, order=order, proof=proof)
		return Response(PaymentProofSerializer(proof).data, status=status.HTTP_201_CREATED)


class OrderPaymentProofReviewView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def post(self, request, proof_id):
		proof = get_object_or_404(PaymentProof.objects.select_related("order"), pk=proof_id)
		serializer = PaymentProofReviewSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		previous_status = proof.order.status
		proof = apply_payment_proof_decision(
			proof,
			approved=serializer.validated_data["approve"],
			reviewer=request.user,
			admin_note=serializer.validated_data.get("admin_note", ""),
		)
		proof.order.refresh_from_db()
		_notify_safe(
			"payment_verified" if serializer.validated_data["approve"] else "payment_rejected",
			user=proof.order.user,
			order=proof.order,
			proof=proof,
		)
		if proof.order.status != previous_status:
			_notify_safe("order_status_updated", user=proof.order.user, order=proof.order)
		return Response(PaymentProofSerializer(proof).data)


class AdminOrderStatusUpdateView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def post(self, request, order_id):
		from .queue import (
			leave_all_item_queues_for_order,
			maybe_enter_queue_for_order,
			recompute_expert_queue,
		)

		order = get_object_or_404(Order, pk=order_id)
		serializer = AdminOrderStatusSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		new_status = serializer.validated_data["status"]

		if new_status == Order.Status.DELIVERED:
			order = mark_order_delivered(order)
			for expert_id in leave_all_item_queues_for_order(order):
				recompute_expert_queue(expert_id)
		elif new_status == Order.Status.COMPLETED:
			order = complete_order_if_paid(order)
			for expert_id in leave_all_item_queues_for_order(order):
				recompute_expert_queue(expert_id)
		elif new_status == Order.Status.IN_PROGRESS:
			order = transition_order_to_in_progress(order)
		elif new_status == Order.Status.PAYMENT_VERIFIED:
			if order.amount_paid <= 0 and not order.payment_proofs.filter(
				status=PaymentProof.VerificationStatus.APPROVED
			).exists():
				raise ValidationError(
					{"amount_paid": "Cannot verify payment with no approved proof or amount paid."}
				)
			if not order.has_minimum_deposit:
				raise ValidationError(
					{
						"amount_paid": (
							"At least 50% deposit must be recorded before marking payment verified."
						)
					}
				)
			assert_order_transition(order, new_status)
			order.status = new_status
			order.save(update_fields=["status", "updated_at"])
			for expert_id in maybe_enter_queue_for_order(order):
				recompute_expert_queue(expert_id)
		elif new_status == Order.Status.CANCELLED:
			order = cancel_order(order)
		else:
			assert_order_transition(order, new_status)
			order.status = new_status
			order.save(update_fields=["status", "updated_at"])

		order.refresh_from_db()
		_notify_safe("order_status_updated", user=order.user, order=order)
		return Response(OrderSerializer(order).data)


class CustomOrderListCreateView(generics.ListCreateAPIView):
	parser_classes = [MultiPartParser, FormParser, JSONParser]

	def get_serializer_class(self):
		if self.request.method == "POST":
			return CustomOrderCreateSerializer
		return CustomOrderSerializer

	def get_queryset(self):
		user = self.request.user
		qs = CustomOrder.objects.select_related("customer").prefetch_related("payment_proofs")
		if getattr(user, "role", None) in ADMIN_ROLES:
			status_filter = self.request.query_params.get("status")
			if status_filter:
				qs = qs.filter(status=status_filter)
			return qs
		return qs.filter(customer=user)

	def perform_create(self, serializer):
		custom_order = serializer.save(customer=self.request.user)
		_notify_safe("custom_order_created", user=self.request.user, custom_order=custom_order)
		try:
			from messaging.services import ensure_conversation_for_custom_order

			ensure_conversation_for_custom_order(custom_order)
		except Exception:
			pass

	def create(self, request, *args, **kwargs):
		serializer = self.get_serializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		self.perform_create(serializer)
		# Return full order payload (create serializer omits id/status).
		body = CustomOrderSerializer(serializer.instance).data
		headers = self.get_success_headers(body)
		return Response(body, status=status.HTTP_201_CREATED, headers=headers)


class CustomOrderDetailView(generics.RetrieveAPIView):
	serializer_class = CustomOrderSerializer

	def get_queryset(self):
		user = self.request.user
		qs = CustomOrder.objects.select_related("customer").prefetch_related("payment_proofs")
		if getattr(user, "role", None) in ADMIN_ROLES:
			return qs
		return qs.filter(customer=user)


class CustomOrderDecisionView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def post(self, request, pk):
		custom_order = get_object_or_404(CustomOrder, pk=pk)
		if custom_order.status != CustomOrder.Status.PENDING_REVIEW:
			raise ValidationError({"status": "Only pending requests can be approved or rejected."})

		serializer = CustomOrderDecisionSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		approve = serializer.validated_data["approve"]
		custom_order.admin_note = serializer.validated_data.get("admin_note", "")

		if approve:
			quoted = serializer.validated_data.get("quoted_price")
			if quoted is None:
				raise ValidationError({"quoted_price": "Quoted price is required when approving."})
			custom_order.quoted_price = quoted
			custom_order.status = CustomOrder.Status.APPROVED
			event = "custom_order_approved"
		else:
			custom_order.status = CustomOrder.Status.REJECTED
			event = "custom_order_rejected"

		custom_order.save()
		_notify_safe(event, user=custom_order.customer, custom_order=custom_order)
		return Response(CustomOrderSerializer(custom_order).data)


class CustomOrderQuoteView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def post(self, request, pk):
		custom_order = get_object_or_404(CustomOrder, pk=pk)
		if custom_order.status not in {
			CustomOrder.Status.PENDING_REVIEW,
			CustomOrder.Status.APPROVED,
		}:
			raise ValidationError({"status": "Cannot set quote in current status."})

		serializer = CustomOrderQuoteSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		custom_order.quoted_price = serializer.validated_data["quoted_price"]
		custom_order.admin_note = serializer.validated_data.get("admin_note", custom_order.admin_note)
		if custom_order.status == CustomOrder.Status.PENDING_REVIEW:
			custom_order.status = CustomOrder.Status.APPROVED
		custom_order.save()
		_notify_safe("custom_order_approved", user=custom_order.customer, custom_order=custom_order)
		return Response(CustomOrderSerializer(custom_order).data)


class CustomOrderConfirmView(APIView):
	def post(self, request, pk):
		EmptySerializer(data=request.data or {}).is_valid(raise_exception=True)
		custom_order = get_object_or_404(CustomOrder, pk=pk, customer=request.user)
		if custom_order.status != CustomOrder.Status.APPROVED:
			raise ValidationError({"status": "Only approved quotes can be confirmed."})
		if custom_order.quoted_price is None:
			raise ValidationError({"quoted_price": "No quote has been set yet."})

		custom_order.customer_confirmed = True
		custom_order.status = CustomOrder.Status.AWAITING_PAYMENT
		custom_order.save(update_fields=["customer_confirmed", "status", "updated_at"])
		return Response(CustomOrderSerializer(custom_order).data)


class CustomOrderPaymentUploadView(APIView):
	parser_classes = [MultiPartParser, FormParser]

	def post(self, request, pk):
		custom_order = get_object_or_404(CustomOrder, pk=pk, customer=request.user)
		allowed = {
			CustomOrder.Status.AWAITING_PAYMENT,
			CustomOrder.Status.PAYMENT_SUBMITTED,
			CustomOrder.Status.IN_PROGRESS,
		}
		if custom_order.status not in allowed:
			raise ValidationError({"status": "Payment cannot be uploaded in the current status."})
		if custom_order.status == CustomOrder.Status.IN_PROGRESS:
			remaining = custom_order.remaining_amount
			if remaining is None or remaining <= 0:
				raise ValidationError({"amount": "This custom order is already fully paid."})

		serializer = CustomOrderPaymentProofCreateSerializer(
			data=request.data,
			context={"custom_order": custom_order, "request": request},
		)
		serializer.is_valid(raise_exception=True)
		proof = serializer.save(
			custom_order=custom_order,
			uploaded_by=request.user,
		)
		# Deposit uploads move awaiting → submitted; remaining uploads keep in_progress.
		if custom_order.status in {
			CustomOrder.Status.AWAITING_PAYMENT,
			CustomOrder.Status.PAYMENT_SUBMITTED,
		}:
			custom_order.status = CustomOrder.Status.PAYMENT_SUBMITTED
			custom_order.save(update_fields=["status", "updated_at"])
		_notify_safe(
			"custom_payment_proof_uploaded",
			user=request.user,
			custom_order=custom_order,
			proof=proof,
		)
		return Response(
			CustomOrderPaymentProofSerializer(proof).data,
			status=status.HTTP_201_CREATED,
		)


class CustomOrderPaymentReviewView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def post(self, request, proof_id):
		proof = get_object_or_404(
			CustomOrderPaymentProof.objects.select_related("custom_order"),
			pk=proof_id,
		)
		serializer = PaymentProofReviewSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)

		if proof.status != CustomOrderPaymentProof.VerificationStatus.PENDING:
			raise ValidationError({"status": "This payment proof was already reviewed."})

		proof.reviewed_by = request.user
		proof.reviewed_at = timezone.now()
		proof.admin_note = serializer.validated_data.get("admin_note", "")
		custom_order = proof.custom_order

		from django.db import transaction

		with transaction.atomic():
			proof = CustomOrderPaymentProof.objects.select_for_update().get(pk=proof.pk)
			if proof.status != CustomOrderPaymentProof.VerificationStatus.PENDING:
				raise ValidationError({"status": "This payment proof was already reviewed."})
			custom_order = CustomOrder.objects.select_for_update().get(pk=custom_order.pk)
			previous_status = custom_order.status
			if serializer.validated_data["approve"]:
				proof.status = CustomOrderPaymentProof.VerificationStatus.APPROVED
				room = custom_order.remaining_amount or Decimal("0.00")
				applied = proof.amount if proof.amount <= room else room
				custom_order.amount_paid = (custom_order.amount_paid + applied).quantize(
					Decimal("0.01")
				)
				# Deposit verification starts production; remaining payments stay in_progress.
				if (
					custom_order.status != CustomOrder.Status.IN_PROGRESS
					and custom_order.has_minimum_deposit
				):
					custom_order.status = CustomOrder.Status.IN_PROGRESS
				proof.save()
				custom_order.save()
				_notify_safe(
					"custom_payment_verified",
					user=custom_order.customer,
					custom_order=custom_order,
				)
			else:
				proof.status = CustomOrderPaymentProof.VerificationStatus.REJECTED
				proof.save()
				other_pending = custom_order.payment_proofs.filter(
					status=CustomOrderPaymentProof.VerificationStatus.PENDING
				).exclude(pk=proof.pk).exists()
				# Rejected deposit → awaiting again; rejected remaining stays in_progress.
				if custom_order.status != CustomOrder.Status.IN_PROGRESS and not other_pending:
					custom_order.status = CustomOrder.Status.AWAITING_PAYMENT
					custom_order.save(update_fields=["status", "updated_at"])
				_notify_safe(
					"custom_payment_rejected",
					user=custom_order.customer,
					custom_order=custom_order,
				)
			if custom_order.status != previous_status:
				_notify_safe(
					"custom_order_status_updated",
					user=custom_order.customer,
					custom_order=custom_order,
				)

		return Response(CustomOrderSerializer(custom_order).data)


class CustomOrderStatusUpdateView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def post(self, request, pk):
		custom_order = get_object_or_404(CustomOrder, pk=pk)
		serializer = CustomOrderStatusSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		new_status = serializer.validated_data["status"]
		if custom_order.status == new_status:
			return Response(CustomOrderSerializer(custom_order).data)
		assert_custom_order_transition(custom_order, new_status)
		if new_status == CustomOrder.Status.IN_PROGRESS and not custom_order.has_minimum_deposit:
			raise ValidationError({"amount_paid": "Minimum 50% deposit required."})
		if new_status == CustomOrder.Status.COMPLETED:
			remaining = custom_order.remaining_amount
			if remaining is None or remaining > 0:
				raise ValidationError(
					{"amount_paid": "Custom order must be fully paid before completion."}
				)
		custom_order.status = new_status
		custom_order.save(update_fields=["status", "updated_at"])
		_notify_safe("custom_order_status_updated", user=custom_order.customer, custom_order=custom_order)
		return Response(CustomOrderSerializer(custom_order).data)
