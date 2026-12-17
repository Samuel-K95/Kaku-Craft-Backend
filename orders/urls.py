from django.urls import path

from . import views

app_name = "orders"

urlpatterns = [
	path("cart/", views.CartDetailView.as_view(), name="cart-detail"),
	path("cart/items/", views.CartAddItemView.as_view(), name="cart-add"),
	path("cart/items/<int:item_id>/", views.CartItemDetailView.as_view(), name="cart-item"),
	path("expert/jobs/", views.ExpertJobListView.as_view(), name="expert-jobs"),
	path(
		"experts/workload/",
		views.ExpertWorkloadListView.as_view(),
		name="experts-workload",
	),
	path("", views.OrderListCreateView.as_view(), name="order-list"),
	path("admin-create/", views.AdminCreateOrderView.as_view(), name="admin-create-order"),
	path("<int:pk>/", views.OrderDetailView.as_view(), name="order-detail"),
	path(
		"<int:order_id>/record-payment/",
		views.AdminRecordPaymentView.as_view(),
		name="order-record-payment",
	),
	path(
		"<int:order_id>/payment-proofs/",
		views.OrderPaymentProofUploadView.as_view(),
		name="order-payment-proof-upload",
	),
	path(
		"payment-proofs/<int:proof_id>/review/",
		views.OrderPaymentProofReviewView.as_view(),
		name="order-payment-proof-review",
	),
	path(
		"<int:order_id>/status/",
		views.AdminOrderStatusUpdateView.as_view(),
		name="order-status",
	),
	path(
		"<int:order_id>/assign-expert/",
		views.AssignExpertView.as_view(),
		name="assign-expert",
	),
	path(
		"<int:order_id>/expert/start/",
		views.ExpertStartView.as_view(),
		name="expert-start",
	),
	path(
		"<int:order_id>/expert/complete/",
		views.ExpertCompleteView.as_view(),
		name="expert-complete",
	),
	path(
		"items/<int:item_id>/assign-expert/",
		views.AssignItemExpertView.as_view(),
		name="assign-item-expert",
	),
	path(
		"items/<int:item_id>/expert-fee/",
		views.ExpertFeeView.as_view(),
		name="item-expert-fee",
	),
	path("expert-payouts/", views.ExpertPayoutListView.as_view(), name="expert-payouts"),
	path(
		"expert-payouts/mark-paid/",
		views.ExpertPayoutMarkPaidView.as_view(),
		name="expert-payouts-mark-paid",
	),
	path(
		"expert-payouts/mark-unpaid/",
		views.ExpertPayoutMarkUnpaidView.as_view(),
		name="expert-payouts-mark-unpaid",
	),
	path(
		"items/<int:item_id>/expert/start/",
		views.ExpertItemStartView.as_view(),
		name="expert-item-start",
	),
	path(
		"items/<int:item_id>/expert/complete/",
		views.ExpertItemCompleteView.as_view(),
		name="expert-item-complete",
	),
	path("custom/", views.CustomOrderListCreateView.as_view(), name="custom-order-list"),
	path("custom/<int:pk>/", views.CustomOrderDetailView.as_view(), name="custom-order-detail"),
	path(
		"custom/<int:pk>/decision/",
		views.CustomOrderDecisionView.as_view(),
		name="custom-order-decision",
	),
	path(
		"custom/<int:pk>/quote/",
		views.CustomOrderQuoteView.as_view(),
		name="custom-order-quote",
	),
	path(
		"custom/<int:pk>/confirm/",
		views.CustomOrderConfirmView.as_view(),
		name="custom-order-confirm",
	),
	path(
		"custom/<int:pk>/payment-proofs/",
		views.CustomOrderPaymentUploadView.as_view(),
		name="custom-order-payment-upload",
	),
	path(
		"custom/payment-proofs/<int:proof_id>/review/",
		views.CustomOrderPaymentReviewView.as_view(),
		name="custom-order-payment-review",
	),
	path(
		"custom/<int:pk>/status/",
		views.CustomOrderStatusUpdateView.as_view(),
		name="custom-order-status",
	),
]
