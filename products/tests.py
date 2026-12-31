import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from products.models import Category, Product, ProductDeleteChallenge

User = get_user_model()


@pytest.fixture
def api_client():
	return APIClient()


@pytest.fixture
def customer(db):
	return User.objects.create_user(
		email="customer2@example.com",
		full_name="Customer Two",
		password="StrongPass!234",
		role=User.Role.CUSTOMER,
	)


@pytest.fixture
def admin_user(db):
	return User.objects.create_user(
		email="admin2@example.com",
		full_name="Admin Two",
		password="StrongPass!234",
		role=User.Role.ADMIN,
	)


@pytest.fixture
def super_admin(db):
	return User.objects.create_user(
		email="superadmin2@example.com",
		full_name="Super Admin Two",
		password="StrongPass!234",
		role=User.Role.SUPER_ADMIN,
	)


@pytest.fixture
def product_data(db):
	toys = Category.objects.create(name="Toys", description="Toys category", is_active=True)
	dolls = Category.objects.create(name="Dolls", description="Dolls category", is_active=True)
	Category.objects.create(name="Hidden", description="Hidden category", is_active=False)

	p1 = Product.objects.create(
		category=toys,
		name="Crochet Bear",
		description="Soft toy bear",
		price="10.00",
		size="S",
		stock_quantity=5,
		production_days=7,
		sold_count=2,
		social_links={"instagram": "https://instagram.com/keku_bear"},
	)
	p2 = Product.objects.create(
		category=dolls,
		name="Crochet Doll",
		description="Customizable doll",
		price="20.00",
		size="M",
		stock_quantity=3,
		production_days=10,
		sold_count=8,
		social_links={"tiktok": "https://tiktok.com/@keku_doll"},
	)
	Product.objects.create(
		category=toys,
		name="Draft Product",
		description="Should not be public",
		price="5.00",
		size="XS",
		stock_quantity=0,
		status=Product.ProductStatus.DRAFT,
		is_active=False,
	)

	return {"categories": (toys, dolls), "products": (p1, p2)}


@pytest.mark.django_db
def test_public_categories_list_returns_only_active(api_client, product_data):
	response = api_client.get(reverse("products:categories-list"))

	assert response.status_code == status.HTTP_200_OK
	names = {item["name"] for item in response.data}
	assert names == {"Toys", "Dolls"}


@pytest.mark.django_db
def test_inactive_category_detail_hidden_from_public(api_client):
	inactive = Category.objects.create(name="Inactive", is_active=False)

	response = api_client.get(reverse("products:categories-detail", args=[inactive.slug]))

	assert response.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.django_db
def test_public_products_list_returns_only_active_products(api_client, product_data):
	response = api_client.get(reverse("products:products-list"))

	assert response.status_code == status.HTTP_200_OK
	names = {item["name"] for item in response.data}
	assert "Crochet Bear" in names
	assert "Crochet Doll" in names
	assert "Draft Product" not in names


@pytest.mark.django_db
def test_admin_can_filter_products_by_is_active(api_client, admin_user, product_data):
	api_client.force_authenticate(user=admin_user)

	inactive = api_client.get(reverse("products:products-list"), {"is_active": "false"})
	assert inactive.status_code == status.HTTP_200_OK
	assert [item["name"] for item in inactive.data] == ["Draft Product"]

	active = api_client.get(reverse("products:products-list"), {"is_active": "true"})
	assert active.status_code == status.HTTP_200_OK
	assert {item["name"] for item in active.data} == {"Crochet Bear", "Crochet Doll"}


@pytest.mark.django_db
def test_product_filters_by_category_price_search_and_ordering(api_client, product_data):
	dolls = product_data["categories"][1]

	by_category = api_client.get(reverse("products:products-list"), {"category": dolls.slug})
	assert by_category.status_code == status.HTTP_200_OK
	assert [item["name"] for item in by_category.data] == ["Crochet Doll"]

	by_price = api_client.get(reverse("products:products-list"), {"min_price": "15", "max_price": "25"})
	assert by_price.status_code == status.HTTP_200_OK
	assert [item["name"] for item in by_price.data] == ["Crochet Doll"]

	by_search = api_client.get(reverse("products:products-list"), {"search": "bear"})
	assert by_search.status_code == status.HTTP_200_OK
	assert [item["name"] for item in by_search.data] == ["Crochet Bear"]

	by_popularity = api_client.get(reverse("products:products-list"), {"ordering": "popularity"})
	assert by_popularity.status_code == status.HTTP_200_OK
	assert by_popularity.data[0]["name"] == "Crochet Doll"


@pytest.mark.django_db
def test_product_detail_uses_slug(api_client, product_data):
	product = product_data["products"][0]
	response = api_client.get(reverse("products:products-detail", args=[product.slug]))

	assert response.status_code == status.HTTP_200_OK
	assert response.data["name"] == "Crochet Bear"

	by_id = api_client.get(reverse("products:products-detail", args=[product.pk]))
	assert by_id.status_code == status.HTTP_200_OK
	assert by_id.data["slug"] == product.slug


@pytest.mark.django_db
def test_invalid_price_filter_returns_400(api_client, product_data):
	response = api_client.get(reverse("products:products-list"), {"min_price": "not-a-number"})

	assert response.status_code == status.HTTP_400_BAD_REQUEST
	assert "min_price" in response.data


@pytest.mark.django_db
def test_customer_cannot_create_category_or_product(api_client, customer, product_data):
	api_client.force_authenticate(user=customer)

	category_response = api_client.post(
		reverse("products:categories-list"),
		{"name": "Cardigans", "description": "Cardigan category", "is_active": True},
		format="json",
	)
	product_response = api_client.post(
		reverse("products:products-list"),
		{
			"category": product_data["categories"][0].id,
			"name": "Cardigan A",
			"description": "Warm cardigan",
			"price": "30.00",
			"size": "L",
			"status": Product.ProductStatus.ACTIVE,
			"is_active": True,
			"social_links": {"instagram": "https://instagram.com/cardigan_a"},
		},
		format="json",
	)

	assert category_response.status_code == status.HTTP_403_FORBIDDEN
	assert product_response.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.django_db
def test_unauthenticated_cannot_create_category_or_product(api_client, product_data):
	category_response = api_client.post(
		reverse("products:categories-list"),
		{"name": "Scarves", "description": "Scarves category", "is_active": True},
		format="json",
	)
	product_response = api_client.post(
		reverse("products:products-list"),
		{
			"category": product_data["categories"][0].id,
			"name": "Scarf A",
			"description": "Warm scarf",
			"price": "12.00",
			"size": "M",
			"status": Product.ProductStatus.ACTIVE,
			"is_active": True,
		},
		format="json",
	)

	assert category_response.status_code == status.HTTP_401_UNAUTHORIZED
	assert product_response.status_code == status.HTTP_401_UNAUTHORIZED


@pytest.mark.django_db
def test_admin_can_create_category_and_product(api_client, admin_user):
	api_client.force_authenticate(user=admin_user)

	category_response = api_client.post(
		reverse("products:categories-list"),
		{"name": "Cardigans", "description": "Cardigan category", "is_active": True},
		format="json",
	)
	assert category_response.status_code == status.HTTP_201_CREATED

	product_response = api_client.post(
		reverse("products:products-list"),
		{
			"category": category_response.data["id"],
			"name": "Blue Cardigan",
			"description": "Soft handmade cardigan",
			"price": "35.50",
			"size": "M",
			"status": Product.ProductStatus.ACTIVE,
			"is_active": True,
			"social_links": {
				"instagram": "https://instagram.com/blue_cardigan",
				"tiktok": "https://tiktok.com/@blue_cardigan",
			},
		},
		format="json",
	)

	assert product_response.status_code == status.HTTP_201_CREATED
	assert Category.objects.filter(name="Cardigans").exists()
	assert Product.objects.filter(name="Blue Cardigan").exists()


@pytest.mark.django_db
def test_slug_generation_handles_duplicate_names():
	category = Category.objects.create(name="Toys")

	p1 = Product.objects.create(
		category=category,
		name="Classic Doll",
		description="A",
		price="10.00",
	)
	p2 = Product.objects.create(
		category=category,
		name="Classic Doll",
		description="B",
		price="11.00",
	)

	assert p1.slug == "classic-doll"
	assert p2.slug == "classic-doll-2"


@pytest.mark.django_db
def test_social_links_validator_rejects_invalid_values():
	category = Category.objects.create(name="Cardigans")
	product = Product(
		category=category,
		name="Bad Social",
		description="Bad data",
		price="9.99",
		social_links={"instagram": "instagram.com/missing-protocol"},
	)

	with pytest.raises(ValidationError):
		product.full_clean()


def _seed_catalog(count, category, **extra):
	return [
		Product.objects.create(
			category=category,
			name=f"Item {i:02d}",
			description="Seeded",
			price=f"{10 + i}.00",
			stock_quantity=extra.get("stock_quantity", 1),
		)
		for i in range(count)
	]


@pytest.mark.django_db
def test_products_list_without_page_params_returns_plain_list(api_client, product_data):
	response = api_client.get(reverse("products:products-list"))

	assert response.status_code == status.HTTP_200_OK
	assert isinstance(response.data, list)


@pytest.mark.django_db
def test_products_pagination_envelope_and_page_sizes(api_client):
	category = Category.objects.create(name="Bags", is_active=True)
	_seed_catalog(27, category)
	url = reverse("products:products-list")

	first = api_client.get(url, {"page": 1, "page_size": 25})
	assert first.status_code == status.HTTP_200_OK
	assert first.data["count"] == 27
	assert first.data["total_pages"] == 2
	assert first.data["page"] == 1
	assert first.data["page_size"] == 25
	assert len(first.data["results"]) == 25
	assert first.data["next"] and first.data["previous"] is None

	second = api_client.get(url, {"page": 2, "page_size": 25})
	assert len(second.data["results"]) == 2
	assert second.data["next"] is None

	# Unsupported sizes fall back to 10; out-of-range pages clamp to the last page.
	odd = api_client.get(url, {"page": 1, "page_size": 7})
	assert odd.data["page_size"] == 10
	clamped = api_client.get(url, {"page": 99, "page_size": 10})
	assert clamped.data["page"] == 3
	assert len(clamped.data["results"]) == 7


@pytest.mark.django_db
def test_products_facets_ignore_refinements(api_client):
	category = Category.objects.create(name="Bags", is_active=True)
	cheap = Product.objects.create(
		category=category, name="Cheap", description="x", price="10.00", colors=["#B85D43"]
	)
	Product.objects.create(
		category=category, name="Pricey", description="x", price="90.00", colors=["#52796F"]
	)

	response = api_client.get(
		reverse("products:products-list"), {"page": 1, "max_price": "20"}
	)

	assert [row["slug"] for row in response.data["results"]] == [cheap.slug]
	facets = response.data["facets"]
	assert float(facets["price_min"]) == 10.0
	assert float(facets["price_max"]) == 90.0
	assert facets["colors"] == ["#52796F", "#B85D43"]


@pytest.mark.django_db
def test_products_filter_by_availability_color_size_and_color_name_search(api_client):
	from products.models import ProductSizeVariant

	bags = Category.objects.create(name="Handbags", is_active=True)
	sweaters = Category.objects.create(name="Sweaters", slug="sweaters", is_active=True)
	in_stock_bag = Product.objects.create(
		category=bags, name="Tote", description="x", price="30.00", stock_quantity=2,
		colors=["#B85D43"],
	)
	preorder_bag = Product.objects.create(
		category=bags, name="Clutch", description="x", price="30.00", stock_quantity=0,
	)
	large_sweater = Product.objects.create(
		category=sweaters, name="Wool Sweater", description="x", price="50.00", stock_quantity=3,
	)
	ProductSizeVariant.objects.create(product=large_sweater, size="Large", stock_quantity=3)
	medium_sweater = Product.objects.create(
		category=sweaters, name="Cotton Sweater", description="x", price="50.00", stock_quantity=1,
	)
	ProductSizeVariant.objects.create(product=medium_sweater, size="Medium", stock_quantity=1)
	url = reverse("products:products-list")

	def slugs(params):
		return {row["slug"] for row in api_client.get(url, {"page": 1, **params}).data["results"]}

	assert preorder_bag.slug in slugs({"availability": "pre_order"})
	assert in_stock_bag.slug not in slugs({"availability": "pre_order"})
	assert slugs({"color": "#b85d43"}) == {in_stock_bag.slug}
	# Size narrows clothing only; non-clothing items stay visible.
	assert slugs({"size": "Large"}) == {in_stock_bag.slug, preorder_bag.slug, large_sweater.slug}
	assert slugs({"search": "terracotta"}) == {in_stock_bag.slug}
	assert api_client.get(url, {"page": 1, "size": "Tiny"}).status_code == status.HTTP_400_BAD_REQUEST


def _request_delete(api_client, payload, monkeypatch):
	monkeypatch.setattr("products.delete_challenge.send_email", lambda **kwargs: True)
	return api_client.post(
		reverse("products:products-delete-request"),
		payload,
		format="json",
	)


def _confirm_delete(api_client, request_id, code):
	return api_client.post(
		reverse("products:products-delete-confirm"),
		{"request_id": str(request_id), "code": code},
		format="json",
	)


@pytest.mark.django_db
def test_direct_product_delete_requires_verification_code(api_client, admin_user, product_data):
	bear = product_data["products"][0]
	api_client.force_authenticate(user=admin_user)

	single = api_client.delete(reverse("products:products-detail", args=[bear.slug]))
	bulk = api_client.post(
		reverse("products:products-bulk-delete"),
		{"ids": [bear.id]},
		format="json",
	)

	assert single.status_code == status.HTTP_400_BAD_REQUEST
	assert bulk.status_code == status.HTTP_400_BAD_REQUEST
	assert Product.objects.filter(pk=bear.pk).exists()


@pytest.mark.django_db
def test_admin_can_delete_single_product_with_email_code(
	api_client, admin_user, product_data, monkeypatch
):
	bear = product_data["products"][0]
	api_client.force_authenticate(user=admin_user)

	requested = _request_delete(api_client, {"slugs": [bear.slug]}, monkeypatch)
	assert requested.status_code == status.HTTP_200_OK
	assert Product.objects.filter(pk=bear.pk).exists()

	challenge = ProductDeleteChallenge.objects.get(pk=requested.data["request_id"])
	confirmed = _confirm_delete(api_client, challenge.id, challenge.code)

	assert confirmed.status_code == status.HTTP_200_OK
	assert confirmed.data["deleted"] == 1
	assert not Product.objects.filter(pk=bear.pk).exists()


@pytest.mark.django_db
def test_admin_can_bulk_delete_selected_products(api_client, admin_user, product_data, monkeypatch):
	bear, doll = product_data["products"]
	draft = Product.objects.get(name="Draft Product")
	api_client.force_authenticate(user=admin_user)

	requested = _request_delete(api_client, {"ids": [bear.id, doll.id]}, monkeypatch)
	challenge = ProductDeleteChallenge.objects.get(pk=requested.data["request_id"])
	response = _confirm_delete(api_client, challenge.id, challenge.code)

	assert requested.status_code == status.HTTP_200_OK
	assert response.status_code == status.HTTP_200_OK
	assert response.data["deleted"] == 2
	assert set(response.data["ids"]) == {bear.id, doll.id}
	assert response.data["all"] is False
	assert not Product.objects.filter(pk__in=[bear.id, doll.id]).exists()
	assert Product.objects.filter(pk=draft.id).exists()


@pytest.mark.django_db
def test_super_admin_can_bulk_delete_selected_products_by_slug(
	api_client, super_admin, product_data, monkeypatch
):
	bear, doll = product_data["products"]
	api_client.force_authenticate(user=super_admin)

	requested = _request_delete(api_client, {"slugs": [bear.slug]}, monkeypatch)
	challenge = ProductDeleteChallenge.objects.get(pk=requested.data["request_id"])
	response = _confirm_delete(api_client, challenge.id, challenge.code)

	assert response.status_code == status.HTTP_200_OK
	assert response.data["deleted"] == 1
	assert response.data["ids"] == [bear.id]
	assert not Product.objects.filter(pk=bear.pk).exists()
	assert Product.objects.filter(pk=doll.pk).exists()


@pytest.mark.django_db
def test_super_admin_can_bulk_delete_all_products(
	api_client, super_admin, product_data, monkeypatch
):
	api_client.force_authenticate(user=super_admin)

	requested = _request_delete(api_client, {"all": True}, monkeypatch)
	challenge = ProductDeleteChallenge.objects.get(pk=requested.data["request_id"])
	response = _confirm_delete(api_client, challenge.id, challenge.code)

	assert requested.status_code == status.HTTP_200_OK
	assert response.status_code == status.HTTP_200_OK
	assert response.data["deleted"] == 3
	assert response.data["all"] is True
	assert Product.objects.count() == 0


@pytest.mark.django_db
def test_wrong_delete_code_does_not_remove_products(
	api_client, admin_user, product_data, monkeypatch
):
	bear = product_data["products"][0]
	api_client.force_authenticate(user=admin_user)

	requested = _request_delete(api_client, {"ids": [bear.id]}, monkeypatch)
	response = _confirm_delete(api_client, requested.data["request_id"], "000000")

	assert requested.status_code == status.HTTP_200_OK
	assert response.status_code == status.HTTP_400_BAD_REQUEST
	assert Product.objects.filter(pk=bear.pk).exists()


@pytest.mark.django_db
def test_customer_cannot_request_product_delete(api_client, customer, product_data):
	api_client.force_authenticate(user=customer)

	response = api_client.post(
		reverse("products:products-delete-request"),
		{"all": True},
		format="json",
	)

	assert response.status_code == status.HTTP_403_FORBIDDEN
	assert Product.objects.count() == 3


@pytest.mark.django_db
def test_unauthenticated_cannot_request_product_delete(api_client, product_data):
	response = api_client.post(
		reverse("products:products-delete-request"),
		{"ids": [product_data["products"][0].id]},
		format="json",
	)

	assert response.status_code == status.HTTP_401_UNAUTHORIZED
	assert Product.objects.count() == 3


@pytest.mark.django_db
def test_delete_request_requires_selection_or_all(api_client, admin_user, product_data):
	api_client.force_authenticate(user=admin_user)

	empty = api_client.post(reverse("products:products-delete-request"), {}, format="json")
	mixed = api_client.post(
		reverse("products:products-delete-request"),
		{"all": True, "ids": [product_data["products"][0].id]},
		format="json",
	)
	missing = api_client.post(
		reverse("products:products-delete-request"),
		{"ids": [999999]},
		format="json",
	)

	assert empty.status_code == status.HTTP_400_BAD_REQUEST
	assert mixed.status_code == status.HTTP_400_BAD_REQUEST
	assert missing.status_code == status.HTTP_400_BAD_REQUEST
	assert Product.objects.count() == 3
