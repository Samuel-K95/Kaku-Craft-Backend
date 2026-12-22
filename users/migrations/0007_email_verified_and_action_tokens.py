from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def mark_existing_verified(apps, schema_editor):
	User = apps.get_model("users", "User")
	User.objects.all().update(email_verified=True)


class Migration(migrations.Migration):
	dependencies = [
		("users", "0006_user_phone"),
	]

	operations = [
		migrations.AddField(
			model_name="user",
			name="email_verified",
			field=models.BooleanField(default=False),
		),
		migrations.RunPython(mark_existing_verified, migrations.RunPython.noop),
		migrations.CreateModel(
			name="EmailActionToken",
			fields=[
				(
					"id",
					models.BigAutoField(
						auto_created=True,
						primary_key=True,
						serialize=False,
						verbose_name="ID",
					),
				),
				(
					"purpose",
					models.CharField(
						choices=[("verify", "Verify email"), ("reset", "Password reset")],
						max_length=16,
					),
				),
				("token", models.CharField(db_index=True, max_length=64, unique=True)),
				("created_at", models.DateTimeField(auto_now_add=True)),
				("used_at", models.DateTimeField(blank=True, null=True)),
				(
					"user",
					models.ForeignKey(
						on_delete=django.db.models.deletion.CASCADE,
						related_name="email_action_tokens",
						to=settings.AUTH_USER_MODEL,
					),
				),
			],
			options={
				"indexes": [
					models.Index(
						fields=["user", "purpose", "used_at"],
						name="users_emailaction_user_purpose",
					)
				],
			},
		),
	]
