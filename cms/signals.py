"""Keep KnowledgeChunk rows roughly fresh when FAQ/product/CMS change."""
from __future__ import annotations

import logging

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from products.models import Product

from .indexing import _cms_doc, _faq_doc, _product_doc, delete_source, reindex_source
from .models import FAQEntry, KnowledgeChunk, SiteContent

logger = logging.getLogger(__name__)


@receiver(post_save, sender=FAQEntry)
def faq_saved(sender, instance: FAQEntry, **kwargs):
	if not instance.is_active:
		delete_source(KnowledgeChunk.SourceType.FAQ, instance.pk)
		return
	title, content = _faq_doc(instance)
	try:
		reindex_source(KnowledgeChunk.SourceType.FAQ, instance.pk, title, content)
	except Exception as exc:
		logger.warning("FAQ reindex skipped: %s", exc)


@receiver(post_delete, sender=FAQEntry)
def faq_deleted(sender, instance: FAQEntry, **kwargs):
	delete_source(KnowledgeChunk.SourceType.FAQ, instance.pk)


@receiver(post_save, sender=Product)
def product_saved(sender, instance: Product, **kwargs):
	shoppable = instance.is_active and instance.status in {
		Product.ProductStatus.ACTIVE,
		Product.ProductStatus.OUT_OF_STOCK,
	}
	if not shoppable:
		delete_source(KnowledgeChunk.SourceType.PRODUCT, instance.pk)
		return
	title, content = _product_doc(instance)
	try:
		reindex_source(KnowledgeChunk.SourceType.PRODUCT, instance.pk, title, content)
	except Exception as exc:
		logger.warning("Product reindex skipped: %s", exc)


@receiver(post_delete, sender=Product)
def product_deleted(sender, instance: Product, **kwargs):
	delete_source(KnowledgeChunk.SourceType.PRODUCT, instance.pk)


@receiver(post_save, sender=SiteContent)
def cms_saved(sender, instance: SiteContent, **kwargs):
	from .indexing import CMS_SECTIONS

	if (
		not instance.is_published
		or instance.section not in CMS_SECTIONS
		or not (instance.body or "").strip()
	):
		delete_source(KnowledgeChunk.SourceType.CMS, instance.pk)
		return
	title, content = _cms_doc(instance)
	try:
		reindex_source(KnowledgeChunk.SourceType.CMS, instance.pk, title, content)
	except Exception as exc:
		logger.warning("CMS reindex skipped: %s", exc)


@receiver(post_delete, sender=SiteContent)
def cms_deleted(sender, instance: SiteContent, **kwargs):
	delete_source(KnowledgeChunk.SourceType.CMS, instance.pk)
