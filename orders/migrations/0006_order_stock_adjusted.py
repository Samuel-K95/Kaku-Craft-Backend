from django.db import migrations, models


class Migration(migrations.Migration):

	dependencies = [
		("orders", "0005_custom_payment_proof_customer_note"),
	]

	operations = [
		migrations.AddField(
			model_name="order",
			name="stock_adjusted",
			field=models.BooleanField(default=False),
		),
	]
