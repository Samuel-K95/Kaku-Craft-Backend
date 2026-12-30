from io import BytesIO

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APIClient

User = get_user_model()


@pytest.fixture
def api_client():
	return APIClient()


@pytest.fixture
def user(db):
	return User.objects.create_user(
		email="customer@example.com",
		full_name="Customer User",
		password="Str0ngPass!234",
		role=User.Role.CUSTOMER,
		email_verified=True,
	)


@pytest.fixture
def super_admin(db):
	return User.objects.create_user(
		email="owner@example.com",
		full_name="Owner User",
		password="Str0ngPass!234",
		role=User.Role.SUPER_ADMIN,
		email_verified=True,
	)


@pytest.mark.django_db
def test_signup_creates_customer_user(api_client, monkeypatch):
	sent = {}

	def fake_send(user):
		sent["email"] = user.email
		return True

	monkeypatch.setattr("users.email_tokens.send_verification_email", fake_send)

	payload = {
		"email": "newcustomer@example.com",
		"full_name": "New Customer",
		"password": "An0therStrong!234",
	}

	response = api_client.post(reverse("users:signup"), payload, format="json")

	assert response.status_code == status.HTTP_201_CREATED
	assert response.data["needs_verification"] is True
	assert "access" not in response.data
	created = User.objects.get(email="newcustomer@example.com")
	assert created.role == User.Role.CUSTOMER
	assert created.email_verified is False
	assert created.check_password("An0therStrong!234")
	assert sent.get("email") == "newcustomer@example.com"


@pytest.mark.django_db
def test_signup_rejects_non_customer_role_for_unauthenticated(api_client):
	payload = {
		"email": "adminrequest@example.com",
		"full_name": "Role Escalation",
		"password": "An0therStrong!234",
		"role": User.Role.ADMIN,
	}

	response = api_client.post(reverse("users:signup"), payload, format="json")

	assert response.status_code == status.HTTP_400_BAD_REQUEST
	assert "role" in response.data


@pytest.mark.django_db
def test_signup_rejects_weak_password(api_client):
	payload = {
		"email": "weakpass@example.com",
		"full_name": "Weak Password",
		"password": "password",
	}

	response = api_client.post(reverse("users:signup"), payload, format="json")

	assert response.status_code == status.HTTP_400_BAD_REQUEST
	assert "password" in response.data


@pytest.mark.django_db
def test_signup_allows_super_admin_to_create_admin(api_client, super_admin):
	api_client.force_authenticate(user=super_admin)
	payload = {
		"email": "admincreated@example.com",
		"full_name": "New Admin",
		"password": "An0therStrong!234",
		"role": User.Role.ADMIN,
	}

	response = api_client.post(reverse("users:signup"), payload, format="json")

	assert response.status_code == status.HTTP_201_CREATED
	created = User.objects.get(email="admincreated@example.com")
	assert created.role == User.Role.ADMIN
	assert created.email_verified is True


@pytest.mark.django_db
def test_admin_cannot_create_admin_user(api_client):
	admin = User.objects.create_user(
		email="existingadmin@example.com",
		full_name="Existing Admin",
		password="Str0ngPass!234",
		role=User.Role.ADMIN,
		email_verified=True,
	)
	api_client.force_authenticate(user=admin)

	payload = {
		"email": "anotheradmin@example.com",
		"full_name": "Another Admin",
		"password": "An0therStrong!234",
		"role": User.Role.ADMIN,
	}

	response = api_client.post(reverse("users:signup"), payload, format="json")

	assert response.status_code == status.HTTP_400_BAD_REQUEST
	assert "role" in response.data


@pytest.mark.django_db
def test_signin_returns_tokens_and_user_payload(api_client, user):
	payload = {"email": user.email, "password": "Str0ngPass!234"}

	response = api_client.post(reverse("users:signin"), payload, format="json")

	assert response.status_code == status.HTTP_200_OK
	assert "access" in response.data
	assert "refresh" in response.data
	assert response.data["user"]["email"] == user.email
	assert response.data["user"]["role"] == User.Role.CUSTOMER


@pytest.mark.django_db
def test_token_refresh_works(api_client, user):
	signin = api_client.post(
		reverse("users:signin"),
		{"email": user.email, "password": "Str0ngPass!234"},
		format="json",
	)

	response = api_client.post(
		reverse("users:refresh"),
		{"refresh": signin.data["refresh"]},
		format="json",
	)

	assert response.status_code == status.HTTP_200_OK
	assert "access" in response.data


@pytest.mark.django_db
def test_profile_endpoint_requires_authentication(api_client):
	response = api_client.get(reverse("users:profile"))

	assert response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_profile_endpoint_returns_current_user(api_client, user):
	api_client.force_authenticate(user=user)

	response = api_client.get(reverse("users:profile"))

	assert response.status_code == status.HTTP_200_OK
	assert response.data["email"] == user.email
	assert response.data["full_name"] == user.full_name


@pytest.mark.django_db
def test_profile_edit_updates_name_and_avatar(api_client, user):
	api_client.force_authenticate(user=user)

	image_io = BytesIO()
	Image.new("RGB", (2, 2), color=(255, 0, 0)).save(image_io, format="PNG")
	image_io.seek(0)
	avatar = SimpleUploadedFile("avatar.png", image_io.read(), content_type="image/png")

	response = api_client.patch(
		reverse("users:edit-profile"),
		{"full_name": "Updated Name", "profile_picture": avatar},
		format="multipart",
	)

	assert response.status_code == status.HTTP_200_OK
	user.refresh_from_db()
	assert user.full_name == "Updated Name"
	assert user.profile_picture


@pytest.mark.django_db
def test_change_password_updates_credentials(api_client, user):
	api_client.force_authenticate(user=user)

	response = api_client.post(
		reverse("users:change-password"),
		{"old_password": "Str0ngPass!234", "new_password": "N3wStrongPass!345"},
		format="json",
	)

	assert response.status_code == status.HTTP_200_OK

	api_client.force_authenticate(user=None)
	old_login = api_client.post(
		reverse("users:signin"),
		{"email": user.email, "password": "Str0ngPass!234"},
		format="json",
	)
	new_login = api_client.post(
		reverse("users:signin"),
		{"email": user.email, "password": "N3wStrongPass!345"},
		format="json",
	)

	assert old_login.status_code == status.HTTP_401_UNAUTHORIZED
	assert new_login.status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_change_password_requires_correct_old_password(api_client, user):
	api_client.force_authenticate(user=user)

	response = api_client.post(
		reverse("users:change-password"),
		{"old_password": "wrong-pass", "new_password": "N3wStrongPass!345"},
		format="json",
	)

	assert response.status_code == status.HTTP_400_BAD_REQUEST
	assert "old_password" in response.data


@pytest.mark.django_db
def test_impersonate_rejects_missing_and_invalid_email(api_client, user):
	impersonator = User.objects.create_user(
		email="impersonator@example.com",
		full_name="Super Admin Impersonator",
		password="Str0ngPass!234",
		role=User.Role.SUPER_ADMIN,
		can_impersonate=True,
		email_verified=True,
	)
	api_client.force_authenticate(user=impersonator)

	missing = api_client.post(reverse("users:impersonate"), {}, format="json")
	assert missing.status_code == status.HTTP_400_BAD_REQUEST
	assert "target_email" in missing.data

	bad = api_client.post(
		reverse("users:impersonate"),
		{"target_email": "not-an-email"},
		format="json",
	)
	assert bad.status_code == status.HTTP_400_BAD_REQUEST
	assert "target_email" in bad.data


@pytest.mark.django_db
def test_impersonate_returns_serialized_tokens(api_client, user):
	impersonator = User.objects.create_user(
		email="impersonator2@example.com",
		full_name="Super Admin Impersonator Two",
		password="Str0ngPass!234",
		role=User.Role.SUPER_ADMIN,
		can_impersonate=True,
		email_verified=True,
	)
	api_client.force_authenticate(user=impersonator)

	response = api_client.post(
		reverse("users:impersonate"),
		{"target_email": user.email},
		format="json",
	)
	assert response.status_code == status.HTTP_200_OK
	assert response.data["impersonating"]["email"] == user.email
	assert response.data["impersonator_id"] == impersonator.id
	assert "access" in response.data
	assert "refresh" in response.data


@pytest.mark.django_db
def test_impersonate_requires_can_impersonate_flag(api_client, user, super_admin):
	api_client.force_authenticate(user=super_admin)

	response = api_client.post(
		reverse("users:impersonate"),
		{"target_email": user.email},
		format="json",
	)
	assert response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_signin_blocks_unverified_email(api_client):
	User.objects.create_user(
		email="pending@example.com",
		full_name="Pending User",
		password="Str0ngPass!234",
		role=User.Role.CUSTOMER,
		email_verified=False,
	)
	response = api_client.post(
		reverse("users:signin"),
		{"email": "pending@example.com", "password": "Str0ngPass!234"},
		format="json",
	)
	assert response.status_code == status.HTTP_401_UNAUTHORIZED
	detail = response.data.get("detail")
	if isinstance(detail, dict):
		assert detail.get("code") == "email_not_verified"
	else:
		assert response.data.get("code") == "email_not_verified" or "verify" in str(detail).lower()


@pytest.mark.django_db
def test_verify_email_and_signin(api_client, monkeypatch):
	from users.models import EmailActionToken

	monkeypatch.setattr("users.email_tokens.send_email", lambda **kwargs: True)
	monkeypatch.setattr("notifications.mail.send_email", lambda **kwargs: True)

	signup = api_client.post(
		reverse("users:signup"),
		{
			"email": "verifyme@example.com",
			"full_name": "Verify Me",
			"password": "An0therStrong!234",
		},
		format="json",
	)
	assert signup.status_code == status.HTTP_201_CREATED
	token = EmailActionToken.objects.get(
		user__email="verifyme@example.com", purpose=EmailActionToken.Purpose.VERIFY
	)
	assert token.token.isdigit()
	assert len(token.token) == 6

	blocked = api_client.post(
		reverse("users:signin"),
		{"email": "verifyme@example.com", "password": "An0therStrong!234"},
		format="json",
	)
	assert blocked.status_code == status.HTTP_401_UNAUTHORIZED

	wrong = api_client.post(
		reverse("users:verify-email"),
		{"email": "verifyme@example.com", "code": "000000"},
		format="json",
	)
	assert wrong.status_code == status.HTTP_400_BAD_REQUEST

	verified = api_client.post(
		reverse("users:verify-email"),
		{"email": "verifyme@example.com", "code": token.token},
		format="json",
	)
	assert verified.status_code == status.HTTP_200_OK
	assert User.objects.get(email="verifyme@example.com").email_verified is True

	signed_in = api_client.post(
		reverse("users:signin"),
		{"email": "verifyme@example.com", "password": "An0therStrong!234"},
		format="json",
	)
	assert signed_in.status_code == status.HTTP_200_OK
	assert "access" in signed_in.data


@pytest.mark.django_db
def test_password_reset_flow(api_client, user, monkeypatch):
	from users.models import EmailActionToken

	monkeypatch.setattr("users.email_tokens.send_email", lambda **kwargs: True)
	monkeypatch.setattr("notifications.mail.send_email", lambda **kwargs: True)

	req = api_client.post(
		reverse("users:password-reset"),
		{"email": user.email},
		format="json",
	)
	assert req.status_code == status.HTTP_200_OK
	token = EmailActionToken.objects.get(
		user=user, purpose=EmailActionToken.Purpose.RESET, used_at__isnull=True
	)

	bad = api_client.post(
		reverse("users:password-reset-confirm"),
		{"token": "not-a-real-token", "new_password": "BrandNewPass!999"},
		format="json",
	)
	assert bad.status_code == status.HTTP_400_BAD_REQUEST

	ok = api_client.post(
		reverse("users:password-reset-confirm"),
		{"token": token.token, "new_password": "BrandNewPass!999"},
		format="json",
	)
	assert ok.status_code == status.HTTP_200_OK

	old = api_client.post(
		reverse("users:signin"),
		{"email": user.email, "password": "Str0ngPass!234"},
		format="json",
	)
	new = api_client.post(
		reverse("users:signin"),
		{"email": user.email, "password": "BrandNewPass!999"},
		format="json",
	)
	assert old.status_code == status.HTTP_401_UNAUTHORIZED
	assert new.status_code == status.HTTP_200_OK


@pytest.mark.django_db
def test_resend_verification_is_generic(api_client, monkeypatch):
	calls = []

	def fake_send(user):
		calls.append(user.email)
		return True

	monkeypatch.setattr("users.email_tokens.send_verification_email", fake_send)
	monkeypatch.setattr("users.views.send_verification_email", fake_send)

	User.objects.create_user(
		email="unverified@example.com",
		full_name="Unverified",
		password="Str0ngPass!234",
		email_verified=False,
	)

	known = api_client.post(
		reverse("users:resend-verification"),
		{"email": "unverified@example.com"},
		format="json",
	)
	unknown = api_client.post(
		reverse("users:resend-verification"),
		{"email": "nobody@example.com"},
		format="json",
	)
	assert known.status_code == status.HTTP_200_OK
	assert unknown.status_code == status.HTTP_200_OK
	assert known.data["detail"] == unknown.data["detail"]
	assert calls == ["unverified@example.com"]


@pytest.mark.django_db
def test_send_email_console_fallback_in_debug(settings):
	from notifications.mail import send_email

	settings.DEBUG = True
	settings.RESEND_API_KEY = ""
	settings.EMAIL_HOST_USER = ""
	settings.EMAIL_HOST_PASSWORD = ""
	assert send_email(to="a@example.com", subject="Hi", text="Body") is True


@pytest.mark.django_db
def test_send_email_uses_smtp_when_resend_missing(settings, mailoutbox):
	from notifications.mail import send_email

	settings.DEBUG = True
	settings.RESEND_API_KEY = ""
	settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
	settings.EMAIL_HOST_USER = "studio@example.com"
	settings.EMAIL_HOST_PASSWORD = "app-password"
	settings.DEFAULT_FROM_EMAIL = "Keku Craft <studio@example.com>"
	assert send_email(to="a@example.com", subject="Hi", text="Body", html="<p>Body</p>") is True
	assert len(mailoutbox) == 1
	assert mailoutbox[0].to == ["a@example.com"]


@pytest.mark.django_db
def test_send_email_fails_closed_without_key(settings):
	from notifications.mail import send_email

	settings.DEBUG = False
	settings.RESEND_API_KEY = ""
	settings.EMAIL_HOST_USER = ""
	settings.EMAIL_HOST_PASSWORD = ""
	assert send_email(to="a@example.com", subject="Hi", text="Body") is False
