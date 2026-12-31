import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

	dependencies = [
		migrations.swappable_dependency(settings.AUTH_USER_MODEL),
		("products", "0003_product_colors"),
	]

	operations = [
		migrations.CreateModel(
			name="ProductDeleteChallenge",
			fields=[
				("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
				("code", models.CharField(max_length=6)),
				("delete_all", models.BooleanField(default=False)),
				("product_ids", models.JSONField(default=list)),
				("product_names", models.JSONField(default=list)),
				("attempts", models.PositiveSmallIntegerField(default=0)),
				("created_at", models.DateTimeField(auto_now_add=True)),
				("used_at", models.DateTimeField(blank=True, null=True)),
				(
					"user",
					models.ForeignKey(
						on_delete=django.db.models.deletion.CASCADE,
						related_name="product_delete_challenges",
						to=settings.AUTH_USER_MODEL,
					),
				),
			],
			options={
				"ordering": ["-created_at"],
			},
		),
		migrations.AddIndex(
			model_name="productdeletechallenge",
			index=models.Index(fields=["user", "used_at"], name="prod_delchal_user_used"),
		),
	]
