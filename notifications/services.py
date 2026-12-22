import logging
import secrets

from django.conf import settings
from django.utils import timezone

from .models import Notification, TelegramLink

logger = logging.getLogger(__name__)

_cached_bot_username: str | None = None


def resolve_telegram_bot_username() -> str:
	"""Prefer the live bot username from Telegram so deep links cannot drift from env."""
	global _cached_bot_username
	if _cached_bot_username:
		return _cached_bot_username

	configured = (getattr(settings, "TELEGRAM_BOT_USERNAME", "") or "").lstrip("@").strip()
	token = (getattr(settings, "TELEGRAM_BOT_TOKEN", "") or "").strip()
	if not token:
		return configured

	try:
		import json
		import urllib.request

		with urllib.request.urlopen(
			f"https://api.telegram.org/bot{token}/getMe", timeout=10
		) as resp:
			body = json.loads(resp.read().decode("utf-8"))
		live = ((body.get("result") or {}).get("username") or "").strip()
		if live:
			if configured and configured.lower() != live.lower():
				logger.warning(
					"TELEGRAM_BOT_USERNAME=%s does not match live bot @%s; using live username.",
					configured,
					live,
				)
			_cached_bot_username = live
			return live
	except Exception as exc:
		logger.warning("Could not resolve Telegram bot username: %s", exc)

	return configured


STATUS_LABELS = {
	"pending_payment": "waiting for deposit",
	"payment_submitted": "checking payment",
	"payment_verified": "payment confirmed",
	"in_progress": "being made",
	"in_production": "being made",
	"delivered": "delivered",
	"completed": "completed",
	"cancelled": "cancelled",
	"pending_review": "awaiting quote",
	"approved": "quote ready",
	"rejected": "rejected",
	"awaiting_payment": "waiting for deposit",
	"not_started": "not started",
}

EVENT_TEMPLATES = {
	"order_placed": (
		"Order placed",
		"Your order #{order_id} is in. Pay the 50% deposit so we can start.",
	),
	"payment_proof_uploaded": (
		"Payment proof received",
		"We received your payment proof for order #{order_id}.",
	),
	"payment_verified": (
		"Payment confirmed",
		"Payment for order #{order_id} was confirmed.",
	),
	"payment_rejected": (
		"Payment rejected",
		"The payment proof for order #{order_id} was rejected. Please upload a new one.",
	),
	"order_status_updated": (
		"Order update",
		"Order #{order_id} is now {status_label}.",
	),
	"item_production_started": (
		"Making started",
		"{item_name} from order #{order_id} is now being made.",
	),
	"item_production_completed": (
		"Item finished",
		"{item_name} from order #{order_id} is finished.",
	),
	"custom_order_created": (
		"Custom order submitted",
		"Your custom order #{custom_order_id} was submitted.",
	),
	"custom_order_approved": (
		"Custom quote ready",
		"Your custom order #{custom_order_id} was approved{quote_suffix}.",
	),
	"custom_order_rejected": (
		"Custom order rejected",
		"Your custom order #{custom_order_id} was rejected.",
	),
	"custom_payment_proof_uploaded": (
		"Custom payment received",
		"Payment proof uploaded for custom order #{custom_order_id}.",
	),
	"custom_payment_verified": (
		"Custom payment confirmed",
		"Payment verified for custom order #{custom_order_id}.",
	),
	"custom_payment_rejected": (
		"Custom payment rejected",
		"The payment proof for custom order #{custom_order_id} was rejected. Please upload a new one.",
	),
	"custom_order_status_updated": (
		"Custom order update",
		"Custom order #{custom_order_id} is now {status_label}.",
	),
	"new_message": ("New message", "You have a new message in conversation #{conversation_id}."),
}


def _human_status(value):
	if not value:
		return ""
	return STATUS_LABELS.get(value, str(value).replace("_", " "))


def _payload_from_kwargs(**kwargs):
	payload = {}
	order = kwargs.get("order")
	if order is not None:
		payload["order_id"] = order.pk
		payload["status"] = getattr(order, "status", None)
		payload["status_label"] = _human_status(payload["status"])
	item = kwargs.get("item")
	if item is not None:
		payload["item_id"] = item.pk
		name = getattr(item, "product_name", "") or "Your item"
		size = (getattr(item, "size", "") or "").strip()
		payload["item_name"] = f"{name} ({size})" if size else name
		item_status = getattr(item, "production_status", None)
		if item_status:
			payload["item_status"] = item_status
			payload["item_status_label"] = _human_status(item_status)
		if "order_id" not in payload and getattr(item, "order_id", None):
			payload["order_id"] = item.order_id
	custom_order = kwargs.get("custom_order")
	if custom_order is not None:
		payload["custom_order_id"] = custom_order.pk
		payload["status"] = getattr(custom_order, "status", payload.get("status"))
		payload["status_label"] = _human_status(payload.get("status"))
		quoted = getattr(custom_order, "quoted_price", None)
		if quoted is not None:
			payload["quoted_price"] = str(quoted)
			payload["quote_suffix"] = f" at {quoted} ETB"
		else:
			payload["quote_suffix"] = ""
	conversation = kwargs.get("conversation")
	if conversation is not None:
		payload["conversation_id"] = conversation.pk
	payload.setdefault("status_label", _human_status(payload.get("status")))
	payload.setdefault("quote_suffix", "")
	payload.setdefault("item_name", "Your item")
	return payload


def create_notification(user, event, **kwargs):
	if user is None:
		return None
	title_template, body_template = EVENT_TEMPLATES.get(
		event, (event.replace("_", " ").title(), event)
	)
	payload = _payload_from_kwargs(**kwargs)
	context = {**payload}
	title = title_template.format(**context) if "{" in title_template else title_template
	try:
		body = body_template.format(**context)
	except KeyError:
		body = body_template

	notification = Notification.objects.create(
		user=user,
		event=event,
		title=title,
		body=body,
		payload=payload,
	)
	return notification


def dispatch_event(event, **kwargs):
	"""Create in-app notification and enqueue Telegram & Email delivery."""
	user = kwargs.pop("user", None)
	notification = create_notification(user, event, **kwargs) if user else None

	user_id = getattr(user, "id", None)
	title = getattr(notification, "title", event)
	body = getattr(notification, "body", "")
	payload = _payload_from_kwargs(**kwargs)

	delivery = {
		"user_id": user_id,
		"event": event,
		"title": title,
		"body": body,
		"payload": payload,
	}

	# 1. Dispatch Telegram Push
	try:
		from .tasks import send_telegram_notification

		send_telegram_notification.delay(**delivery)
	except Exception as exc:
		logger.warning("Telegram queue failed (%s); sending inline.", exc)
		try:
			from .tasks import _run_send

			_run_send(**delivery)
		except Exception:
			logger.exception("Telegram dispatch failed for %s", event)

	# 2. Dispatch Transactional Email
	try:
		from .tasks import send_email_notification

		send_email_notification.delay(**delivery)
	except Exception as exc:
		logger.warning("Email queue failed (%s); sending inline.", exc)
		try:
			from .tasks import _run_email_send

			_run_email_send(**delivery)
		except Exception:
			logger.exception("Email dispatch failed for %s", event)

	return notification


def ensure_telegram_link(user):
	link, created = TelegramLink.objects.get_or_create(
		user=user,
		defaults={"link_token": secrets.token_urlsafe(24)},
	)
	if not created and not link.link_token:
		link.link_token = secrets.token_urlsafe(24)
		link.save(update_fields=["link_token"])
	return link


def activate_telegram_link(token, chat_id):
	link = TelegramLink.objects.filter(link_token=token).select_related("user").first()
	if not link:
		return None
	link.telegram_chat_id = str(chat_id)
	link.is_active = True
	link.linked_at = timezone.now()
	# Rotate so the same deep-link cannot rebind another chat later.
	link.link_token = secrets.token_urlsafe(24)
	link.save(update_fields=["telegram_chat_id", "is_active", "linked_at", "link_token"])
	return link


def send_telegram_message(chat_id, text):
	token = getattr(settings, "TELEGRAM_BOT_TOKEN", "") or ""
	if not token or not chat_id:
		logger.info("Telegram skipped (missing token/chat_id): %s", text[:120])
		return False

	try:
		import urllib.parse
		import urllib.request

		url = f"https://api.telegram.org/bot{token}/sendMessage"
		data = urllib.parse.urlencode(
			{"chat_id": chat_id, "text": text}
		).encode("utf-8")
		req = urllib.request.Request(url, data=data, method="POST")
		with urllib.request.urlopen(req, timeout=10) as resp:
			return 200 <= resp.status < 300
	except Exception as exc:
		logger.warning("Telegram send failed: %s", exc)
		return False
