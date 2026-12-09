from django.db import migrations, models


class Migration(migrations.Migration):

	dependencies = [
		("orders", "0006_order_stock_adjusted"),
	]

	operations = [
		migrations.AddField(
			model_name="orderitem",
			name="stock_taken",
			field=models.PositiveIntegerField(default=0),
		),
	]
