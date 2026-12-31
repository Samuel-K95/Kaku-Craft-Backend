"""Email-code confirmation for catalog product deletion."""
from __future__ import annotations

import secrets

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from notifications.mail import send_email

from .models import Product, ProductDeleteChallenge


def mask_email(email: str) -> str:
	local, _, domain = (email or "").partition("@")
	if not domain:
		return email
	visible = local[:1]
	return f"{visible}***@{domain}"


def _normalize_code(raw_code: str) -> str:
	return "".join(ch for ch in (raw_code or "") if ch.isdigit())


def _new_code() -> str:
	length = ProductDeleteChallenge.CODE_LENGTH
	return f"{secrets.randbelow(10 ** length):0{length}d}"


def resolve_delete_targets(*, delete_all: bool, ids: list[int], slugs: list[str]) -> list[Product]:
	if delete_all:
		return list(Product.objects.order_by("id"))
	if ids:
		found_ids = set(Product.objects.filter(pk__in=ids).values_list("id", flat=True))
		missing_ids = sorted(set(ids) - found_ids)
		if missing_ids:
			raise ValidationError({"ids": f"Unknown product ids: {missing_ids}."})
	if slugs:
		found_slugs = set(Product.objects.filter(slug__in=slugs).values_list("slug", flat=True))
		missing_slugs = sorted(set(slugs) - found_slugs)
		if missing_slugs:
			raise ValidationError({"slugs": f"Unknown product slugs: {missing_slugs}."})
	match_ids = set()
	if ids:
		match_ids.update(Product.objects.filter(pk__in=ids).values_list("id", flat=True))
	if slugs:
		match_ids.update(Product.objects.filter(slug__in=slugs).values_list("id", flat=True))
	return list(Product.objects.filter(pk__in=match_ids).order_by("id"))


def send_product_delete_email(user, challenge: ProductDeleteChallenge) -> bool:
	names = [str(name) for name in (challenge.product_names or [])]
	count = len(challenge.product_ids or [])
	if challenge.delete_all:
		scope = f"every product in the catalog ({count} item{'s' if count != 1 else ''})"
	elif count == 1:
		scope = f'the product "{names[0]}"' if names else "1 product"
	else:
		scope = f"{count} selected products"
	listed = names[:8]
	extra = count - len(listed)
	item_lines = "\n".join(f"- {name}" for name in listed)
	if extra > 0:
		item_lines = f"{item_lines}\n- and {extra} more" if item_lines else f"- and {extra} more"
	minutes = ProductDeleteChallenge.TTL_MINUTES
	subject = "Confirm product deletion on Keku Craft"
	text = (
		f"Hello {user.full_name or 'there'},\n\n"
		f"You asked to delete {scope} from the Keku Craft catalog.\n\n"
		f"{item_lines}\n\n"
		f"Use this code to confirm the deletion:\n\n"
		f"{challenge.code}\n\n"
		f"This code expires in {minutes} minutes.\n"
		f"If you did not request this, ignore this email. The products will stay in the catalog.\n\n"
		f"Keku Craft Studio"
	)
	html_items = "".join(f"<li>{name}</li>" for name in listed)
	if extra > 0:
		html_items += f"<li>and {extra} more</li>"
	html = (
		f"<p>Hello {user.full_name or 'there'},</p>"
		f"<p>You asked to delete {scope} from the Keku Craft catalog.</p>"
		f"<ul>{html_items}</ul>"
		f"<p>Use this code to confirm the deletion:</p>"
		f'<p style="font-size:28px;letter-spacing:0.3em;font-weight:700;">{challenge.code}</p>'
		f"<p>This code expires in {minutes} minutes. "
		f"If you did not request this, ignore this email. The products will stay in the catalog.</p>"
		f"<p>Keku Craft Studio</p>"
	)
	return send_email(to=user.email, subject=subject, text=text, html=html)


def issue_delete_challenge(user, *, delete_all: bool, ids: list[int], slugs: list[str]) -> ProductDeleteChallenge:
	if getattr(user, "has_placeholder_email", False):
		raise ValidationError({"detail": "This account has no email address that can receive a verification code."})
	products = resolve_delete_targets(delete_all=delete_all, ids=ids, slugs=slugs)
	if not products:
		raise ValidationError({"detail": "There are no products to delete."})
	ProductDeleteChallenge.objects.filter(user=user, used_at__isnull=True).update(used_at=timezone.now())
	challenge = ProductDeleteChallenge.objects.create(
		user=user,
		code=_new_code(),
		delete_all=delete_all,
		product_ids=[product.id for product in products],
		product_names=[product.name for product in products],
	)
	sent = send_product_delete_email(user, challenge)
	if not sent:
		challenge.mark_used()
		raise ValidationError({"detail": "Could not send the verification email. Try again."})
	return challenge


def resend_delete_challenge(user, challenge: ProductDeleteChallenge) -> ProductDeleteChallenge:
	if challenge.user_id != user.id or challenge.is_used:
		raise ValidationError({"detail": "This deletion request is no longer valid."})
	challenge.code = _new_code()
	challenge.attempts = 0
	challenge.created_at = timezone.now()
	challenge.save(update_fields=["code", "attempts", "created_at"])
	sent = send_product_delete_email(user, challenge)
	if not sent:
		raise ValidationError({"detail": "Could not send the verification email. Try again."})
	return challenge


def delete_products_by_ids(product_ids: list[int]) -> list[int]:
	from django.db import transaction as db_transaction

	with db_transaction.atomic():
		locked_ids = list(
			Product.objects.select_for_update()
			.filter(pk__in=product_ids)
			.order_by("id")
			.values_list("id", flat=True)
		)
		products = list(Product.objects.filter(pk__in=locked_ids))
		deleted_ids = [product.id for product in products]
		for product in products:
			product.delete()
	return deleted_ids


@transaction.atomic
def confirm_delete_challenge(user, request_id, raw_code: str) -> dict:
	challenge = (
		ProductDeleteChallenge.objects.select_for_update()
		.filter(pk=request_id, user=user)
		.first()
	)
	if not challenge or challenge.is_used or challenge.is_expired:
		raise ValidationError({"detail": "Invalid or expired verification code."})
	code = _normalize_code(raw_code)
	if len(code) != ProductDeleteChallenge.CODE_LENGTH or not secrets.compare_digest(challenge.code, code):
		challenge.attempts += 1
		update_fields = ["attempts"]
		if challenge.attempts >= ProductDeleteChallenge.MAX_ATTEMPTS:
			challenge.used_at = timezone.now()
			update_fields.append("used_at")
		challenge.save(update_fields=update_fields)
		raise ValidationError({"detail": "Invalid or expired verification code."})

	deleted_ids = delete_products_by_ids(list(challenge.product_ids or []))
	challenge.mark_used()
	return {
		"deleted": len(deleted_ids),
		"ids": deleted_ids,
		"all": challenge.delete_all,
	}
