from datetime import timedelta

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone

# Admin-created customers without a real email get an address on this domain;
# nothing is ever delivered to it.
PLACEHOLDER_EMAIL_DOMAIN = "offline.kekucraft.local"


class UserManager(BaseUserManager):
	def create_user(self, email, password=None, role=None, **extra_fields):
		if not email:
			raise ValueError("Users must have an email address")

		email = self.normalize_email(email)
		extra_fields.setdefault("is_active", True)
		role = role or User.Role.CUSTOMER

		if role in [User.Role.ADMIN, User.Role.SUPER_ADMIN]:
			extra_fields.setdefault("is_staff", True)

		user = self.model(email=email, role=role, **extra_fields)
		user.set_password(password)
		user.save(using=self._db)
		return user

	def create_superuser(self, email, password=None, **extra_fields):
		extra_fields.setdefault("is_staff", True)
		extra_fields.setdefault("is_superuser", True)
		extra_fields.setdefault("email_verified", True)

		if extra_fields.get("is_staff") is not True:
			raise ValueError("Superuser must have is_staff=True.")
		if extra_fields.get("is_superuser") is not True:
			raise ValueError("Superuser must have is_superuser=True.")

		return self.create_user(email, password, role=User.Role.SUPER_ADMIN, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
	class Role(models.TextChoices):
		CUSTOMER = "customer", "Customer"
		EXPERT = "expert", "Expert"
		ADMIN = "admin", "Admin"
		SUPER_ADMIN = "super_admin", "Super Admin"

	email = models.EmailField(unique=True)
	full_name = models.CharField(max_length=255)
	phone = models.CharField(max_length=32, blank=True, default="")
	profile_picture = models.ImageField(upload_to="profile_pictures/", blank=True, null=True)
	role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
	is_active = models.BooleanField(default=True)
	is_staff = models.BooleanField(default=False)
	can_impersonate = models.BooleanField(
		default=False, help_text="Allows this user to sign in as any other user."
	)
	email_verified = models.BooleanField(default=False)
	date_joined = models.DateTimeField(auto_now_add=True)

	objects = UserManager()

	USERNAME_FIELD = "email"
	REQUIRED_FIELDS = ["full_name"]

	def __str__(self):
		return self.email

	@property
	def has_placeholder_email(self) -> bool:
		return self.email.lower().endswith(f"@{PLACEHOLDER_EMAIL_DOMAIN}")


class EmailActionToken(models.Model):
	class Purpose(models.TextChoices):
		VERIFY = "verify", "Verify email"
		RESET = "reset", "Password reset"

	VERIFY_TTL_MINUTES = 15
	VERIFY_CODE_LENGTH = 6
	RESET_TTL_HOURS = 1

	user = models.ForeignKey(
		settings.AUTH_USER_MODEL,
		on_delete=models.CASCADE,
		related_name="email_action_tokens",
	)
	purpose = models.CharField(max_length=16, choices=Purpose.choices)
	# Verify codes are 6 digits and can repeat across users; reset tokens stay unique in practice.
	token = models.CharField(max_length=64, db_index=True)
	created_at = models.DateTimeField(auto_now_add=True)
	used_at = models.DateTimeField(null=True, blank=True)

	class Meta:
		indexes = [
			models.Index(fields=["user", "purpose", "used_at"]),
		]

	def __str__(self):
		return f"EmailActionToken<{self.purpose} user={self.user_id}>"

	@property
	def is_used(self) -> bool:
		return self.used_at is not None

	@property
	def is_expired(self) -> bool:
		if self.purpose == self.Purpose.VERIFY:
			return self.created_at < timezone.now() - timedelta(
				minutes=self.VERIFY_TTL_MINUTES
			)
		return self.created_at < timezone.now() - timedelta(hours=self.RESET_TTL_HOURS)

	def mark_used(self):
		self.used_at = timezone.now()
		self.save(update_fields=["used_at"])
