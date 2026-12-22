"""Outbound email via Resend, with SMTP fallback when Gmail/SMTP is configured."""
from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request

from django.conf import settings

logger = logging.getLogger(__name__)


def _smtp_configured() -> bool:
	user = (getattr(settings, "EMAIL_HOST_USER", "") or "").strip()
	password = (getattr(settings, "EMAIL_HOST_PASSWORD", "") or "").strip()
	return bool(user and password)


def _send_via_smtp(*, to: str, subject: str, text: str, html: str | None, from_addr: str) -> bool:
	from django.core.mail import EmailMultiAlternatives

	message = EmailMultiAlternatives(
		subject=subject,
		body=text,
		from_email=from_addr,
		to=[to],
	)
	if html:
		message.attach_alternative(html, "text/html")
	sent = message.send(fail_silently=False)
	return sent > 0


def send_email(*, to: str, subject: str, text: str, html: str | None = None) -> bool:
	"""
	Send one email.

	Priority:
	1. Resend when RESEND_API_KEY is set
	2. SMTP when EMAIL_HOST_USER / EMAIL_HOST_PASSWORD are set
	3. DEBUG console log
	4. Fail closed outside DEBUG
	"""
	if not to:
		return False

	api_key = (getattr(settings, "RESEND_API_KEY", "") or "").strip()
	from_addr = (
		getattr(settings, "EMAIL_FROM", None)
		or getattr(settings, "DEFAULT_FROM_EMAIL", None)
		or "Keku Craft <onboarding@resend.dev>"
	)

	if api_key:
		payload = {
			"from": from_addr,
			"to": [to],
			"subject": subject,
			"text": text,
		}
		if html:
			payload["html"] = html

		req = urllib.request.Request(
			"https://api.resend.com/emails",
			data=json.dumps(payload).encode("utf-8"),
			method="POST",
			headers={
				"Authorization": f"Bearer {api_key}",
				"Content-Type": "application/json",
			},
		)
		try:
			with urllib.request.urlopen(req, timeout=15) as resp:
				ok = 200 <= resp.status < 300
				if not ok:
					logger.warning("Resend returned %s for %s", resp.status, to)
				return ok
		except urllib.error.HTTPError as exc:
			body = exc.read().decode("utf-8", errors="replace")[:500]
			logger.warning("Resend HTTP error for %s: %s %s", to, exc.code, body)
			return False
		except Exception as exc:
			logger.warning("Resend send failed for %s: %s", to, exc)
			return False

	if _smtp_configured():
		try:
			return _send_via_smtp(to=to, subject=subject, text=text, html=html, from_addr=from_addr)
		except Exception as exc:
			logger.warning("SMTP send failed for %s: %s", to, exc)
			return False

	if getattr(settings, "DEBUG", False):
		logger.info(
			"[mail:console] to=%s subject=%s\n%s",
			to,
			subject,
			text,
		)
		return True

	logger.error("No email provider configured; cannot send email to %s", to)
	return False
