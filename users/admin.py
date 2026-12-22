from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
	ordering = ("email",)
	list_display = ("email", "full_name", "role", "email_verified", "is_staff", "is_active")
	list_filter = ("role", "email_verified", "is_staff", "is_active")
	fieldsets = (
		(None, {"fields": ("email", "password")}),
		(_("Personal info"), {"fields": ("full_name", "phone", "profile_picture", "role")}),
		(
			_("Permissions"),
			{
				"fields": (
					"is_active",
					"email_verified",
					"is_staff",
					"is_superuser",
					"can_impersonate",
					"groups",
					"user_permissions",
				)
			},
		),
		(_("Important dates"), {"fields": ("last_login", "date_joined")}),
	)
	add_fieldsets = (
		(
			None,
			{
				"classes": ("wide",),
				"fields": (
					"email",
					"full_name",
					"password1",
					"password2",
					"role",
					"is_staff",
					"is_active",
					"email_verified",
				),
			},
		),
	)
	search_fields = ("email", "full_name")
