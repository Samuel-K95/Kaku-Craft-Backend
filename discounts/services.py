from decimal import Decimal

from django.utils import timezone

from .models import Discount

CENT = Decimal("0.01")


def running_discounts(now=None) -> list[Discount]:
    now = now or timezone.now()
    return list(
        Discount.objects.filter(is_active=True, starts_at__lte=now, ends_at__gte=now)
        .prefetch_related("products", "categories")
        .order_by("ends_at", "pk")
    )


def apply_percent(price: Decimal, percent: Decimal) -> Decimal:
    return (Decimal(price) * (Decimal("100") - Decimal(percent)) / Decimal("100")).quantize(CENT)


class DiscountIndex:
    """Running discounts, resolved per product. Build once per request / order."""

    def __init__(self, discounts: list[Discount]):
        self._rows = [
            (
                d,
                d.applies_to_all,
                {p.pk for p in d.products.all()},
                {c.pk for c in d.categories.all()},
            )
            for d in discounts
        ]

    def best_for(self, product) -> Discount | None:
        """Highest percent wins; ties go to the sale ending soonest."""
        best = None
        for discount, applies_to_all, product_ids, category_ids in self._rows:
            if not (
                applies_to_all
                or product.pk in product_ids
                or product.category_id in category_ids
            ):
                continue
            if best is None or discount.percent > best.percent:
                best = discount
        return best

    def sale_price(self, product) -> tuple[Decimal, Discount | None]:
        discount = self.best_for(product)
        if discount is None:
            return Decimal(product.price).quantize(CENT), None
        return apply_percent(product.price, discount.percent), discount

    def discounted_product_filter(self):
        """Q object matching every product covered by a running discount (None = no sale)."""
        from django.db.models import Q

        if any(applies_to_all for _, applies_to_all, _, _ in self._rows):
            return Q()
        product_ids = set().union(*(ids for _, _, ids, _ in self._rows)) if self._rows else set()
        category_ids = set().union(*(ids for _, _, _, ids in self._rows)) if self._rows else set()
        if not product_ids and not category_ids:
            return None
        return Q(pk__in=product_ids) | Q(category_id__in=category_ids)


def build_discount_index(now=None) -> DiscountIndex:
    return DiscountIndex(running_discounts(now))


def discount_index_from_context(context: dict) -> DiscountIndex:
    """Share one index across a serializer tree (list views, nested carts)."""
    index = context.get("discount_index")
    if index is None:
        index = build_discount_index()
        context["discount_index"] = index
    return index
