from django.db import migrations, models


class Migration(migrations.Migration):

	dependencies = [
		("orders", "0007_orderitem_stock_taken"),
	]

	operations = [
		migrations.AddField(
			model_name="orderitem",
			name="stock_required",
			field=models.BooleanField(default=False),
		),
	]
