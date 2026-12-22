"""Issue and consume email verification / password-reset tokens."""
from __future__ import annotations

import logging
import secrets

from django.contrib.auth import get_user_model
from django.db import transaction

from notifications.mail import send_email
from users.models import EmailActionToken

logger = logging.getLogger(__name__)
User = get_user_model()


def _issue_token(user, purpose: str) -> EmailActionToken:
	from django.utils import timezone

	# Invalidate prior unused tokens of the same purpose.
	EmailActionToken.objects.filter(
		user=user, purpose=purpose, used_at__isnull=True
	).update(used_at=timezone.now())

	return EmailActionToken.objects.create(
		user=user,
		purpose=purpose,
		token=secrets.token_urlsafe(32),
	)


def issue_verification_token(user) -> EmailActionToken:
	return _issue_token(user, EmailActionToken.Purpose.VERIFY)


def issue_reset_token(user) -> EmailActionToken:
	return _issue_token(user, EmailActionToken.Purpose.RESET)


def send_verification_email(user) -> bool:
	from django.conf import settings

	token = issue_verification_token(user)
	base = (getattr(settings, "FRONTEND_URL", "") or "").rstrip("/")
	link = f"{base}/verify-email?token={token.token}" if base else token.token
	subject = "Verify your Keku Craft email"
	text = (
		f"Hello {user.full_name or 'there'},\n\n"
		f"Confirm your email to finish creating your Keku Craft account:\n\n"
		f"{link}\n\n"
		f"This link expires in {EmailActionToken.VERIFY_TTL_HOURS} hours.\n\n"
		f"— Keku Craft Studio"
	)
	html = (
		f"<p>Hello {user.full_name or 'there'},</p>"
		f"<p>Confirm your email to finish creating your Keku Craft account.</p>"
		f'<p><a href="{link}">Verify email</a></p>'
		f"<p>This link expires in {EmailActionToken.VERIFY_TTL_HOURS} hours.</p>"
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


@transaction.atomic
def verify_email_with_token(raw_token: str) -> User | None:
	token = consume_token(raw_token, EmailActionToken.Purpose.VERIFY)
	if not token:
		return None
	user = token.user
	user.email_verified = True
	user.save(update_fields=["email_verified"])
	token.mark_used()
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
	# Invalidate other reset tokens
	from django.utils import timezone

	EmailActionToken.objects.filter(
		user=user, purpose=EmailActionToken.Purpose.RESET, used_at__isnull=True
	).update(used_at=timezone.now())
	return user
