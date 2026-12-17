from decimal import Decimal

import django.core.validators
from django.db import migrations, models


def drop_non_percent_discounts(apps, schema_editor):
    Discount = apps.get_model("discounts", "Discount")
    Discount.objects.exclude(discount_type="percent").delete()
    Discount.objects.filter(value__gt=Decimal("99")).update(value=Decimal("99"))


class Migration(migrations.Migration):

    dependencies = [
        ("discounts", "0002_discount_usage_caps"),
        ("products", "0003_product_colors"),
    ]

    operations = [
        migrations.RunPython(drop_non_percent_discounts, migrations.RunPython.noop),
        migrations.RemoveField(model_name="discount", name="code"),
        migrations.RemoveField(model_name="discount", name="discount_type"),
        migrations.RemoveField(model_name="discount", name="max_uses"),
        migrations.RemoveField(model_name="discount", name="times_used"),
        migrations.RenameField(model_name="discount", old_name="value", new_name="percent"),
        migrations.AlterField(
            model_name="discount",
            name="percent",
            field=models.DecimalField(
                decimal_places=2,
                max_digits=5,
                validators=[
                    django.core.validators.MinValueValidator(Decimal("0.01")),
                    django.core.validators.MaxValueValidator(Decimal("99")),
                ],
            ),
        ),
        migrations.AddField(
            model_name="discount",
            name="categories",
            field=models.ManyToManyField(blank=True, related_name="discounts", to="products.category"),
        ),
    ]
