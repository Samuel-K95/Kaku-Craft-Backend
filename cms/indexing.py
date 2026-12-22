"""Build and upsert KnowledgeChunk rows for the RAG assistant."""
from __future__ import annotations

import logging

from django.db import transaction

from products.models import Product

from .models import FAQEntry, KnowledgeChunk, SiteContent

logger = logging.getLogger(__name__)

CMS_SECTIONS = {
	SiteContent.Section.ABOUT,
	SiteContent.Section.CONTACT,
	SiteContent.Section.FAQ,
	SiteContent.Section.FOOTER,
	SiteContent.Section.HOME_ABOUT_TEASER,
}


def _faq_doc(entry: FAQEntry) -> tuple[str, str]:
	title = entry.question.strip()
	parts = [entry.question.strip(), entry.answer.strip()]
	if entry.keywords.strip():
		parts.append(f"Keywords: {entry.keywords.strip()}")
	return title, "\n\n".join(p for p in parts if p)


def _product_doc(product: Product) -> tuple[str, str]:
	title = product.name.strip()
	lines = [
		f"Product: {product.name}",
		f"Category: {product.category.name if product.category_id else '—'}",
		f"Status: {product.get_status_display()}",
		f"Price (ETB): {product.price}",
		f"Typical production days: {product.production_days}",
	]
	if product.description:
		lines.append(product.description.strip())
	if product.colors:
		lines.append(f"Available colors: {', '.join(str(c) for c in product.colors)}")
	return title, "\n".join(lines)


def _cms_doc(entry: SiteContent) -> tuple[str, str]:
	title = (entry.title or entry.key).strip()
	parts = [
		f"Section: {entry.get_section_display()}",
		f"Title: {title}",
	]
	if entry.body:
		parts.append(entry.body.strip())
	if entry.data and isinstance(entry.data, dict):
		# Keep JSON short — stringify shallow keys only.
		bits = []
		for key, val in list(entry.data.items())[:12]:
			if isinstance(val, (str, int, float, bool)):
				bits.append(f"{key}: {val}")
		if bits:
			parts.append("Details:\n" + "\n".join(bits))
	return title, "\n\n".join(parts)


def collect_documents() -> list[dict]:
	docs: list[dict] = []

	for faq in FAQEntry.objects.filter(is_active=True):
		title, content = _faq_doc(faq)
		docs.append(
			{
				"source_type": KnowledgeChunk.SourceType.FAQ,
				"source_id": str(faq.pk),
				"title": title[:300],
				"content": content,
			}
		)

	products = (
		Product.objects.filter(
			is_active=True,
			status__in=[
				Product.ProductStatus.ACTIVE,
				Product.ProductStatus.OUT_OF_STOCK,
			],
		)
		.select_related("category")
	)
	for product in products:
		title, content = _product_doc(product)
		docs.append(
			{
				"source_type": KnowledgeChunk.SourceType.PRODUCT,
				"source_id": str(product.pk),
				"title": title[:300],
				"content": content,
			}
		)

	cms_qs = SiteContent.objects.filter(
		is_published=True, section__in=CMS_SECTIONS
	).exclude(body="")
	for entry in cms_qs:
		title, content = _cms_doc(entry)
		if len(content.strip()) < 20:
			continue
		docs.append(
			{
				"source_type": KnowledgeChunk.SourceType.CMS,
				"source_id": str(entry.pk),
				"title": title[:300],
				"content": content,
			}
		)

	# Role-tagged platform knowledge base (cms/kb_entries.py)
	try:
		from cms.kb_entries import KB_ENTRIES, chunk_text

		for entry in KB_ENTRIES:
			docs.append(
				{
					"source_type": KnowledgeChunk.SourceType.CMS,
					"source_id": f"kb:{entry['id']}",
					"title": entry["title"][:300],
					"content": chunk_text(entry),
				}
			)
	except Exception as exc:
		logger.warning("KB entries unavailable during collect_documents: %s", exc)

	return docs


def upsert_chunk(
	*,
	source_type: str,
	source_id: str,
	title: str,
	content: str,
	embedding: list[float] | None = None,
) -> KnowledgeChunk:
	chunk, _ = KnowledgeChunk.objects.update_or_create(
		source_type=source_type,
		source_id=str(source_id),
		defaults={
			"title": title[:300],
			"content": content,
			"embedding": embedding or [],
		},
	)
	return chunk


def reindex_source(source_type: str, source_id: str, title: str, content: str) -> KnowledgeChunk | None:
	"""Upsert one text chunk. Embeddings are unused now that Ask Keku is keyword FAQ only."""
	return upsert_chunk(
		source_type=source_type,
		source_id=source_id,
		title=title,
		content=content,
		embedding=[],
	)


def delete_source(source_type: str, source_id: str) -> int:
	deleted, _ = KnowledgeChunk.objects.filter(
		source_type=source_type, source_id=str(source_id)
	).delete()
	return deleted


@transaction.atomic
def rebuild_index(*, embed: bool | None = None) -> dict:
	"""Replace the full knowledge index from live FAQ / product / CMS rows."""
	docs = collect_documents()

	KnowledgeChunk.objects.all().delete()
	KnowledgeChunk.objects.bulk_create(
		[
			KnowledgeChunk(
				source_type=doc["source_type"],
				source_id=doc["source_id"],
				title=doc["title"],
				content=doc["content"],
				embedding=[],
			)
			for doc in docs
		]
	)
	return {
		"chunks": len(docs),
		"embedded": False,
		"by_type": {
			"faq": sum(1 for d in docs if d["source_type"] == KnowledgeChunk.SourceType.FAQ),
			"product": sum(
				1 for d in docs if d["source_type"] == KnowledgeChunk.SourceType.PRODUCT
			),
			"cms": sum(1 for d in docs if d["source_type"] == KnowledgeChunk.SourceType.CMS),
		},
	}
