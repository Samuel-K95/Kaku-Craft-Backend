from datetime import timedelta
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from discounts.models import Discount
from orders.models import Order
from products.models import Category, Product

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def admin_client(db):
    admin = User.objects.create_user(
        email="sales-admin@example.com",
        full_name="Sales Admin",
        password="StrongPass!234",
        role=User.Role.ADMIN,
    )
    client = APIClient()
    client.force_authenticate(user=admin)
    return client


@pytest.fixture
def hats(db):
    return Category.objects.create(name="Hats", is_active=True)


@pytest.fixture
def product(hats):
    return Product.objects.create(
        category=hats,
        name="Beanie",
        description="Warm",
        price=Decimal("40.00"),
        stock_quantity=5,
        is_active=True,
        status=Product.ProductStatus.ACTIVE,
    )


@pytest.fixture
def other_product(db):
    bags = Category.objects.create(name="Bags", is_active=True)
    return Product.objects.create(
        category=bags,
        name="Tote",
        description="Roomy",
        price=Decimal("100.00"),
        stock_quantity=5,
        is_active=True,
        status=Product.ProductStatus.ACTIVE,
    )


def _sale(percent, *, products=(), categories=(), applies_to_all=False, days=(-1, 30), active=True):
    now = timezone.now()
    discount = Discount.objects.create(
        name=f"{percent}% sale",
        percent=Decimal(percent),
        applies_to_all=applies_to_all,
        starts_at=now + timedelta(days=days[0]),
        ends_at=now + timedelta(days=days[1]),
        is_active=active,
    )
    discount.products.set(products)
    discount.categories.set(categories)
    return discount


def _detail(client, product):
    return client.get(reverse("products:products-detail", args=[product.slug])).data


@pytest.mark.django_db
def test_product_without_sale_has_no_discount(api_client, product):
    data = _detail(api_client, product)
    assert data["discount"] is None
    assert data["sale_price"] == "40.00"


@pytest.mark.django_db
def test_category_sale_applies_and_best_percent_wins(api_client, product, other_product, hats):
    _sale("10", categories=[hats])
    _sale("25", products=[product])
    data = _detail(api_client, product)
    assert data["discount"]["percent"] == "25.00"
    assert data["sale_price"] == "30.00"
    assert _detail(api_client, other_product)["discount"] is None


@pytest.mark.django_db
def test_paused_scheduled_and_ended_sales_do_not_apply(api_client, product):
    _sale("50", applies_to_all=True, active=False)
    _sale("50", applies_to_all=True, days=(2, 10))
    _sale("50", applies_to_all=True, days=(-10, -1))
    assert _detail(api_client, product)["discount"] is None


@pytest.mark.django_db
def test_on_sale_filter(api_client, product, other_product):
    url = reverse("products:products-list")
    assert api_client.get(url, {"on_sale": "1"}).data == []
    _sale("15", products=[other_product])
    slugs = [p["slug"] for p in api_client.get(url, {"on_sale": "1"}).data]
    assert slugs == [other_product.slug]


@pytest.mark.django_db
def test_checkout_uses_sale_price_and_records_it(api_client, product):
    _sale("25", products=[product])
    buyer = User.objects.create_user(
        email="sale-buyer@example.com", full_name="Buyer", password="StrongPass!234"
    )
    api_client.force_authenticate(user=buyer)
    api_client.post(reverse("orders:cart-add"), {"product_id": product.id, "quantity": 2}, format="json")

    cart = api_client.get(reverse("orders:cart-detail")).data
    assert cart["items"][0]["unit_price"] == "30.00"
    assert cart["items"][0]["list_price"] == "40.00"
    assert cart["total_price"] == "60.00"

    order = api_client.post(reverse("orders:order-list"), {}, format="json")
    assert order.status_code == status.HTTP_201_CREATED
    line = order.data["items"][0]
    assert line["unit_price"] == "30.00"
    assert line["list_price"] == "40.00"
    assert line["discount_percent"] == "25.00"
    assert Order.objects.get(pk=order.data["id"]).total_price == Decimal("60.00")


@pytest.mark.django_db
def test_admin_discount_crud(admin_client, product, hats):
    now = timezone.now()
    url = reverse("discounts:discount-list")
    payload = {
        "name": "Holiday",
        "percent": "20",
        "category_ids": [hats.id],
        "starts_at": (now - timedelta(hours=1)).isoformat(),
        "ends_at": (now + timedelta(days=5)).isoformat(),
    }
    created = admin_client.post(url, payload, format="json")
    assert created.status_code == status.HTTP_201_CREATED, created.data
    assert created.data["status"] == "running"
    detail_url = reverse("discounts:discount-detail", args=[created.data["id"]])

    assert len(admin_client.get(url).data) == 1

    paused = admin_client.patch(detail_url, {"is_active": False}, format="json")
    assert paused.data["status"] == "paused"

    widened = admin_client.patch(detail_url, {"applies_to_all": True}, format="json")
    assert widened.data["category_ids"] == []

    assert admin_client.delete(detail_url).status_code == status.HTTP_204_NO_CONTENT
    assert not Discount.objects.exists()


@pytest.mark.django_db
def test_discount_validation(admin_client, product):
    now = timezone.now()
    url = reverse("discounts:discount-list")
    base = {
        "name": "Bad",
        "starts_at": now.isoformat(),
        "ends_at": (now + timedelta(days=1)).isoformat(),
        "product_ids": [product.id],
    }
    assert admin_client.post(url, {**base, "percent": "100"}, format="json").status_code == 400
    assert admin_client.post(url, {**base, "percent": "0"}, format="json").status_code == 400
    no_scope = {**base, "percent": "10", "product_ids": []}
    assert "scope" in admin_client.post(url, no_scope, format="json").data
    backwards = {**base, "percent": "10", "ends_at": (now - timedelta(days=1)).isoformat()}
    assert admin_client.post(url, backwards, format="json").status_code == 400


@pytest.mark.django_db
def test_discount_api_requires_admin(api_client):
    assert api_client.get(reverse("discounts:discount-list")).status_code in (401, 403)
