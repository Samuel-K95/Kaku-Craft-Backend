from django.db import migrations, models


class Migration(migrations.Migration):

	dependencies = [
		("discounts", "0001_initial"),
	]

	operations = [
		migrations.AddField(
			model_name="discount",
			name="max_uses",
			field=models.PositiveIntegerField(blank=True, null=True),
		),
		migrations.AddField(
			model_name="discount",
			name="times_used",
			field=models.PositiveIntegerField(default=0),
		),
	]
