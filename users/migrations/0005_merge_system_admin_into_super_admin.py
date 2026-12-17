from django.db import migrations, models


def merge_system_admin_into_super_admin(apps, schema_editor):
    User = apps.get_model("users", "User")
    User.objects.filter(role="system_admin").update(role="super_admin", is_staff=True)


class Migration(migrations.Migration):

    dependencies = [
        ("users", "0004_merge_user_role_into_customer"),
    ]

    operations = [
        migrations.RunPython(merge_system_admin_into_super_admin, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="user",
            name="role",
            field=models.CharField(
                choices=[
                    ("customer", "Customer"),
                    ("expert", "Expert"),
                    ("admin", "Admin"),
                    ("super_admin", "Super Admin"),
                ],
                default="customer",
                max_length=20,
            ),
        ),
    ]
