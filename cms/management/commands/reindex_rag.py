from django.core.management.base import BaseCommand

from cms.indexing import rebuild_index


class Command(BaseCommand):
	help = "Rebuild KnowledgeChunk text index from FAQs, products, CMS, and KB."

	def add_arguments(self, parser):
		parser.add_argument(
			"--no-embed",
			action="store_true",
			help="Kept for compatibility. Embeddings are no longer generated.",
		)
		parser.add_argument(
			"--require-embed",
			action="store_true",
			help="Kept for compatibility. Embeddings are no longer generated.",
		)

	def handle(self, *args, **options):
		stats = rebuild_index(embed=False)
		self.stdout.write(
			self.style.SUCCESS(
				f"Indexed {stats['chunks']} chunks "
				f"(faq={stats['by_type']['faq']}, "
				f"product={stats['by_type']['product']}, "
				f"cms={stats['by_type']['cms']})"
			)
		)
