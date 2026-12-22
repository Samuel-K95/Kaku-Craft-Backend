import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from cms.models import FAQEntry, KnowledgeChunk, SiteContent
from products.models import Category, Product

User = get_user_model()


@pytest.fixture
def api_client():
	return APIClient()


@pytest.fixture
def admin_user(db):
	return User.objects.create_user(
		email="cmsadmin@example.com",
		full_name="CMS Admin",
		password="StrongPass!234",
		role=User.Role.ADMIN,
		email_verified=True,
	)


@pytest.mark.django_db
def test_public_cms_and_assistant(api_client, admin_user):
	SiteContent.objects.create(
		key="home-hero",
		section=SiteContent.Section.HOME_HERO,
		title="Keku Craft",
		body="Handmade crochet",
		is_published=True,
	)
	FAQEntry.objects.create(
		question="How do payments work?",
		answer="Pay 50% deposit then upload a screenshot for verification.",
		keywords="payment,deposit,50%",
		is_active=True,
	)

	content = api_client.get(reverse("cms:content-list"))
	assert content.status_code == status.HTTP_200_OK
	assert len(content.data) == 1

	ask = api_client.post(
		reverse("cms:assistant-ask"),
		{"question": "Tell me about payment deposit"},
		format="json",
	)
	assert ask.status_code == status.HTTP_200_OK
	assert "50%" in ask.data["answer"]

	api_client.force_authenticate(user=admin_user)
	analytics = api_client.get(reverse("cms:analytics"), {"range": "monthly"})
	assert analytics.status_code == status.HTTP_200_OK
	assert "totals" in analytics.data
	assert "timeseries" in analytics.data
	assert "popular_products" in analytics.data

	bad_range = api_client.get(reverse("cms:analytics"), {"range": "daily"})
	assert bad_range.status_code == status.HTTP_400_BAD_REQUEST
	assert "range" in bad_range.data

	empty_ask = api_client.post(reverse("cms:assistant-ask"), {}, format="json")
	assert empty_ask.status_code == status.HTTP_400_BAD_REQUEST
	assert "question" in empty_ask.data


@pytest.mark.django_db
def test_reindex_rag_creates_chunks():
	FAQEntry.objects.create(
		question="Shipping time?",
		answer="Most pieces ship in 7–14 days after deposit.",
		keywords="shipping,delivery",
		is_active=True,
	)
	cat = Category.objects.create(name="Scarves", is_active=True)
	Product.objects.create(
		category=cat,
		name="Wool Scarf",
		description="Soft hand-knit scarf.",
		price="450.00",
		stock_quantity=3,
		is_active=True,
		status=Product.ProductStatus.ACTIVE,
	)
	SiteContent.objects.create(
		key="about-studio",
		section=SiteContent.Section.ABOUT,
		title="Our studio",
		body="Keku Craft is a crochet atelier in Addis Ababa focused on custom fiber work.",
		is_published=True,
	)

	call_command("reindex_rag", "--no-embed")
	assert KnowledgeChunk.objects.filter(source_type="faq").exists()
	assert KnowledgeChunk.objects.filter(source_type="product").exists()
	assert KnowledgeChunk.objects.filter(source_type="cms").exists()
	assert not KnowledgeChunk.objects.exclude(embedding=[]).exists()


@pytest.mark.django_db
def test_assistant_answers_from_faq_keywords(api_client):
	FAQEntry.objects.create(
		question="Custom orders?",
		answer="Yes — submit a custom request with reference images.",
		keywords="custom,commission",
		is_active=True,
	)
	ask = api_client.post(
		reverse("cms:assistant-ask"),
		{"question": "Can I place a custom commission?"},
		format="json",
	)
	assert ask.status_code == status.HTTP_200_OK
	assert "custom" in ask.data["answer"].lower() or "reference" in ask.data["answer"].lower()
