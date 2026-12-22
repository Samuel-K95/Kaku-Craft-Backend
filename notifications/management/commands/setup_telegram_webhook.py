"""Register the Telegram bot webhook with Telegram's API."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
	help = (
		"Call Telegram setWebhook for /api/notifications/telegram/webhook/ "
		"using API_PUBLIC_URL (or RENDER_EXTERNAL_HOSTNAME) and TELEGRAM_WEBHOOK_SECRET."
	)

	def add_arguments(self, parser):
		parser.add_argument(
			"--delete",
			action="store_true",
			help="Delete the webhook instead of setting it (useful before local polling).",
		)
		parser.add_argument(
			"--drop-pending",
			action="store_true",
			help="Ask Telegram to drop pending updates when setting the webhook.",
		)

	def handle(self, *args, **options):
		token = (getattr(settings, "TELEGRAM_BOT_TOKEN", "") or "").strip()
		if not token:
			raise CommandError("TELEGRAM_BOT_TOKEN is not configured.")

		if options["delete"]:
			self._call(token, "deleteWebhook", {"drop_pending_updates": True})
			self.stdout.write(self.style.SUCCESS("Telegram webhook deleted."))
			return

		base = (getattr(settings, "API_PUBLIC_URL", "") or "").rstrip("/")
		if not base:
			raise CommandError(
				"API_PUBLIC_URL is empty (and RENDER_EXTERNAL_HOSTNAME was not set). "
				"Set API_PUBLIC_URL=https://your-api.example"
			)
		secret = (getattr(settings, "TELEGRAM_WEBHOOK_SECRET", "") or "").strip()
		if not secret and not getattr(settings, "DEBUG", False):
			raise CommandError(
				"TELEGRAM_WEBHOOK_SECRET is required outside DEBUG before setting the webhook."
			)

		webhook_url = f"{base}/api/notifications/telegram/webhook/"
		payload = {
			"url": webhook_url,
			"allowed_updates": json.dumps(["message"]),
		}
		if secret:
			payload["secret_token"] = secret
		if options["drop_pending"]:
			payload["drop_pending_updates"] = True

		result = self._call(token, "setWebhook", payload)
		self.stdout.write(self.style.SUCCESS(f"Webhook set to {webhook_url}"))
		self.stdout.write(json.dumps(result, indent=2))

	def _call(self, token: str, method: str, payload: dict) -> dict:
		url = f"https://api.telegram.org/bot{token}/{method}"
		data = urllib.parse.urlencode(
			{k: ("true" if v is True else "false" if v is False else v) for k, v in payload.items()}
		).encode("utf-8")
		req = urllib.request.Request(url, data=data, method="POST")
		try:
			with urllib.request.urlopen(req, timeout=20) as resp:
				body = json.loads(resp.read().decode("utf-8"))
		except urllib.error.HTTPError as exc:
			detail = exc.read().decode("utf-8", errors="replace")[:400]
			raise CommandError(f"Telegram {method} failed ({exc.code}): {detail}") from exc
		except Exception as exc:
			raise CommandError(f"Telegram {method} failed: {exc}") from exc

		if not body.get("ok"):
			raise CommandError(f"Telegram {method} rejected: {body}")
		return body
