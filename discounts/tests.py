from datetime import timedelta
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from discounts.models import Discount
from products.models import Category, Product


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def product(db):
    category = Category.objects.create(name="Hats", is_active=True)
    return Product.objects.create(
        category=category,
        name="Beanie",
        description="Warm",
        price=Decimal("40.00"),
        stock_quantity=5,
        is_active=True,
        status=Product.ProductStatus.ACTIVE,
    )


@pytest.fixture
def active_discount(db):
    now = timezone.now()
    return Discount.objects.create(
        name="Spring",
        code="SPRING10",
        discount_type=Discount.DiscountType.PERCENT,
        value=Decimal("10.00"),
        applies_to_all=True,
        starts_at=now - timedelta(days=1),
        ends_at=now + timedelta(days=30),
        is_active=True,
    )


@pytest.mark.django_db
def test_discount_validate_rejects_missing_code(api_client):
    response = api_client.post(reverse("discounts:validate"), {}, format="json")
    assert response.status_code == status.HTTP_400_BAD_REQUEST
    assert "code" in response.data


@pytest.mark.django_db
def test_discount_validate_preview_shape(api_client, product, active_discount):
    response = api_client.post(
        reverse("discounts:validate"),
        {
            "code": active_discount.code,
            "product_ids": [product.id],
            "quantities": [2],
        },
        format="json",
    )
    assert response.status_code == status.HTTP_200_OK
    assert response.data["code"] == active_discount.code
    assert "subtotal" in response.data
    assert "savings" in response.data
    assert "total" in response.data
