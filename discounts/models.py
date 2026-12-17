from decimal import Decimal

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from products.models import Category, Product

MAX_DISCOUNT_PERCENT = Decimal("99")


class Discount(models.Model):
    """Automatic percentage sale; applies without any code while it is running."""

    name = models.CharField(max_length=120)
    percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01")), MaxValueValidator(MAX_DISCOUNT_PERCENT)],
    )
    applies_to_all = models.BooleanField(default=False)
    products = models.ManyToManyField(Product, blank=True, related_name="discounts")
    categories = models.ManyToManyField(Category, blank=True, related_name="discounts")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-starts_at"]

    def __str__(self):
        return f"{self.name} ({self.percent}%)"

    @property
    def status(self) -> str:
        if not self.is_active:
            return "paused"
        now = timezone.now()
        if now < self.starts_at:
            return "scheduled"
        if now > self.ends_at:
            return "ended"
        return "running"
