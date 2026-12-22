from django.db import migrations, models


class Migration(migrations.Migration):
	dependencies = [
		("cms", "0002_alter_sitecontent_section"),
	]

	operations = [
		migrations.CreateModel(
			name="KnowledgeChunk",
			fields=[
				(
					"id",
					models.BigAutoField(
						auto_created=True,
						primary_key=True,
						serialize=False,
						verbose_name="ID",
					),
				),
				(
					"source_type",
					models.CharField(
						choices=[
							("faq", "FAQ"),
							("product", "Product"),
							("cms", "CMS"),
						],
						max_length=20,
					),
				),
				("source_id", models.CharField(db_index=True, max_length=64)),
				("title", models.CharField(max_length=300)),
				("content", models.TextField()),
				("embedding", models.JSONField(blank=True, default=list)),
				("updated_at", models.DateTimeField(auto_now=True)),
				("created_at", models.DateTimeField(auto_now_add=True)),
			],
			options={
				"ordering": ["source_type", "title"],
			},
		),
		migrations.AddIndex(
			model_name="knowledgechunk",
			index=models.Index(
				fields=["source_type", "source_id"],
				name="cms_knowled_source__7c0d1a_idx",
			),
		),
		migrations.AddConstraint(
			model_name="knowledgechunk",
			constraint=models.UniqueConstraint(
				fields=("source_type", "source_id"),
				name="cms_knowledgechunk_source_uniq",
			),
		),
	]
