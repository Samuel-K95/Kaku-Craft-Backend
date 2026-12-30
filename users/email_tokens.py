"""Issue and consume email verification codes / password-reset tokens."""
from __future__ import annotations

import logging
import secrets

from django.contrib.auth import get_user_model
from django.db import transaction

from notifications.mail import send_email
from users.models import EmailActionToken

logger = logging.getLogger(__name__)
User = get_user_model()


def _invalidate_unused(user, purpose: str) -> None:
	from django.utils import timezone

	EmailActionToken.objects.filter(
		user=user, purpose=purpose, used_at__isnull=True
	).update(used_at=timezone.now())


def _issue_token(user, purpose: str) -> EmailActionToken:
	_invalidate_unused(user, purpose)
	return EmailActionToken.objects.create(
		user=user,
		purpose=purpose,
		token=secrets.token_urlsafe(32),
	)


def _issue_verification_code(user) -> EmailActionToken:
	_invalidate_unused(user, EmailActionToken.Purpose.VERIFY)
	code = f"{secrets.randbelow(10 ** EmailActionToken.VERIFY_CODE_LENGTH):0{EmailActionToken.VERIFY_CODE_LENGTH}d}"
	return EmailActionToken.objects.create(
		user=user,
		purpose=EmailActionToken.Purpose.VERIFY,
		token=code,
	)


def issue_verification_token(user) -> EmailActionToken:
	return _issue_verification_code(user)


def issue_reset_token(user) -> EmailActionToken:
	return _issue_token(user, EmailActionToken.Purpose.RESET)


def send_verification_email(user) -> bool:
	record = issue_verification_token(user)
	code = record.token
	minutes = EmailActionToken.VERIFY_TTL_MINUTES
	subject = "Your Keku Craft verification code"
	text = (
		f"Hello {user.full_name or 'there'},\n\n"
		f"Use this code to finish creating your Keku Craft account:\n\n"
		f"{code}\n\n"
		f"This code expires in {minutes} minutes.\n"
		f"If you did not create an account, you can ignore this email.\n\n"
		f"— Keku Craft Studio"
	)
	html = (
		f"<p>Hello {user.full_name or 'there'},</p>"
		f"<p>Use this code to finish creating your Keku Craft account:</p>"
		f'<p style="font-size:28px;letter-spacing:0.3em;font-weight:700;">{code}</p>'
		f"<p>This code expires in {minutes} minutes. "
		f"If you did not create an account, you can ignore this email.</p>"
		f"<p>— Keku Craft Studio</p>"
	)
	return send_email(to=user.email, subject=subject, text=text, html=html)


def send_password_reset_email(user) -> bool:
	from django.conf import settings

	token = issue_reset_token(user)
	base = (getattr(settings, "FRONTEND_URL", "") or "").rstrip("/")
	link = f"{base}/reset-password?token={token.token}" if base else token.token
	subject = "Reset your Keku Craft password"
	text = (
		f"Hello {user.full_name or 'there'},\n\n"
		f"Use this link to choose a new password:\n\n"
		f"{link}\n\n"
		f"This link expires in {EmailActionToken.RESET_TTL_HOURS} hour.\n"
		f"If you did not request a reset, you can ignore this email.\n\n"
		f"— Keku Craft Studio"
	)
	html = (
		f"<p>Hello {user.full_name or 'there'},</p>"
		f"<p>Use this link to choose a new password:</p>"
		f'<p><a href="{link}">Reset password</a></p>'
		f"<p>This link expires in {EmailActionToken.RESET_TTL_HOURS} hour. "
		f"If you did not request a reset, ignore this email.</p>"
		f"<p>— Keku Craft Studio</p>"
	)
	return send_email(to=user.email, subject=subject, text=text, html=html)


def consume_token(raw_token: str, purpose: str) -> EmailActionToken | None:
	token = (
		EmailActionToken.objects.select_related("user")
		.filter(token=raw_token, purpose=purpose)
		.first()
	)
	if not token or token.is_used or token.is_expired:
		return None
	return token


def _normalize_code(raw_code: str) -> str:
	return "".join(ch for ch in (raw_code or "") if ch.isdigit())


@transaction.atomic
def verify_email_with_code(email: str, raw_code: str) -> User | None:
	code = _normalize_code(raw_code)
	if len(code) != EmailActionToken.VERIFY_CODE_LENGTH:
		return None
	user = User.objects.filter(email__iexact=(email or "").strip()).first()
	if not user:
		return None
	record = (
		EmailActionToken.objects.select_related("user")
		.filter(
			user=user,
			purpose=EmailActionToken.Purpose.VERIFY,
			token=code,
			used_at__isnull=True,
		)
		.order_by("-created_at")
		.first()
	)
	if not record or record.is_expired:
		return None
	user.email_verified = True
	user.save(update_fields=["email_verified"])
	record.mark_used()
	return user


@transaction.atomic
def reset_password_with_token(raw_token: str, new_password: str) -> User | None:
	token = consume_token(raw_token, EmailActionToken.Purpose.RESET)
	if not token:
		return None
	user = token.user
	user.set_password(new_password)
	user.save(update_fields=["password"])
	token.mark_used()
	from django.utils import timezone

	EmailActionToken.objects.filter(
		user=user, purpose=EmailActionToken.Purpose.RESET, used_at__isnull=True
	).update(used_at=timezone.now())
	return user
