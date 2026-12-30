from django.db import migrations, models


class Migration(migrations.Migration):
	dependencies = [
		("users", "0007_email_verified_and_action_tokens"),
	]

	operations = [
		migrations.AlterField(
			model_name="emailactiontoken",
			name="token",
			field=models.CharField(db_index=True, max_length=64),
		),
	]
