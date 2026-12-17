from django.db import migrations, models


def merge_user_into_customer(apps, schema_editor):
    User = apps.get_model("users", "User")
    User.objects.filter(role="user").update(role="customer")


class Migration(migrations.Migration):

    dependencies = [
        ("users", "0003_add_expert_system_admin_roles"),
    ]

    operations = [
        migrations.RunPython(merge_user_into_customer, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="user",
            name="role",
            field=models.CharField(
                choices=[
                    ("customer", "Customer"),
                    ("expert", "Expert"),
                    ("admin", "Admin"),
                    ("super_admin", "Super Admin"),
                    ("system_admin", "System Admin"),
                ],
                default="customer",
                max_length=20,
            ),
        ),
    ]
