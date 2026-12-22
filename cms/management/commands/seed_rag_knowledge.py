"""
Seed / refresh role-tagged knowledge base entries into the RAG index.

Usage:
  python manage.py seed_rag_knowledge
  python manage.py seed_rag_knowledge --reindex
"""

from __future__ import annotations

from django.core.management.base import BaseCommand

from cms.indexing import rebuild_index, upsert_chunk
from cms.kb_entries import KB_ENTRIES, chunk_text
from cms.models import KnowledgeChunk


class Command(BaseCommand):
	help = (
		"Upsert cms/kb_entries.py into KnowledgeChunk rows (source_id=kb:<id>). "
		"With --reindex, rebuild FAQ+product+CMS+KB text chunks in one pass."
	)

	def add_arguments(self, parser):
		parser.add_argument(
			"--reindex",
			action="store_true",
			help="Full rebuild via rebuild_index() (includes kb entries from collect_documents).",
		)

	def handle(self, *args, **options):
		if options["reindex"]:
			stats = rebuild_index()
			self.stdout.write(
				self.style.SUCCESS(
					f"Reindexed {stats['chunks']} chunks "
					f"(faq={stats['by_type']['faq']}, product={stats['by_type']['product']}, "
					f"cms={stats['by_type']['cms']}; embedded={stats['embedded']})."
				)
			)
			kb_count = KnowledgeChunk.objects.filter(source_id__startswith="kb:").count()
			self.stdout.write(self.style.SUCCESS(f"Knowledge base rows present: {kb_count}"))
			return

		# Upsert only KB rows (preserve FAQ/product chunks).
		for entry in KB_ENTRIES:
			upsert_chunk(
				source_type=KnowledgeChunk.SourceType.CMS,
				source_id=f"kb:{entry['id']}",
				title=entry["title"][:300],
				content=chunk_text(entry),
				embedding=[],
			)

		self.stdout.write(self.style.SUCCESS(f"Upserted {len(KB_ENTRIES)} kb:* chunks."))
