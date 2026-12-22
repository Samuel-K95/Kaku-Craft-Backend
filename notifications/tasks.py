import logging

logger = logging.getLogger(__name__)


def _run_send(user_id=None, event="", title="", body="", payload=None):
	from .models import TelegramLink
	from .services import send_telegram_message

	if not user_id:
		return {"sent": False, "reason": "no_user"}

	link = (
		TelegramLink.objects.filter(user_id=user_id, is_active=True)
		.exclude(telegram_chat_id="")
		.first()
	)
	if not link:
		return {"sent": False, "reason": "not_linked"}

	text = f"{title}\n{body}".strip()
	ok = send_telegram_message(link.telegram_chat_id, text)
	if not ok:
		logger.warning("Telegram %s not delivered for user #%s", event, user_id)
	return {"sent": ok, "event": event, "payload": payload or {}}


def _run_email_send(user_id=None, event="", title="", body="", payload=None):
	from django.contrib.auth import get_user_model

	from .mail import send_email

	if not user_id:
		return {"sent": False, "reason": "no_user"}

	User = get_user_model()
	user = User.objects.filter(pk=user_id).first()
	if not user or not user.email or user.has_placeholder_email:
		return {"sent": False, "reason": "no_email"}

	try:
		subject = f"[Keku Craft] {title}"
		text = (
			f"Hello {user.full_name or 'Valued Customer'},\n\n"
			f"{body}\n\n"
			f"---\n"
			f"Keku Craft Studio • Addis Ababa, Ethiopia\n"
			f"Artisan Handmade Crochet & Bespoke Orders"
		)
		html = (
			f"<p>Hello {user.full_name or 'Valued Customer'},</p>"
			f"<p>{body}</p>"
			f"<hr/>"
			f"<p>Keku Craft Studio • Addis Ababa, Ethiopia</p>"
		)
		ok = send_email(to=user.email, subject=subject, text=text, html=html)
		return {"sent": ok, "event": event, "recipient": user.email}
	except Exception as exc:
		logger.warning("Email dispatch failed for user #%s: %s", user_id, exc)
		return {"sent": False, "reason": str(exc)}



try:
	from celery import shared_task

	@shared_task(name="notifications.send_telegram_notification")
	def send_telegram_notification(user_id=None, event="", title="", body="", payload=None):
		return _run_send(user_id, event, title, body, payload)

	@shared_task(name="notifications.send_email_notification")
	def send_email_notification(user_id=None, event="", title="", body="", payload=None):
		return _run_email_send(user_id, event, title, body, payload)

except Exception:  # Celery not installed — sync fallback
	class _SyncTelegramTask:
		@staticmethod
		def delay(**kwargs):
			return _run_send(**kwargs)

		@staticmethod
		def __call__(**kwargs):
			return _run_send(**kwargs)

	class _SyncEmailTask:
		@staticmethod
		def delay(**kwargs):
			return _run_email_send(**kwargs)

		@staticmethod
		def __call__(**kwargs):
			return _run_email_send(**kwargs)

	send_telegram_notification = _SyncTelegramTask()
	send_email_notification = _SyncEmailTask()
