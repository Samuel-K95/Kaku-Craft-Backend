from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("products", "0002_stock_production_variants"),
    ]

    operations = [
        migrations.AddField(
            model_name="product",
            name="colors",
            field=models.JSONField(blank=True, default=list),
        ),
    ]
