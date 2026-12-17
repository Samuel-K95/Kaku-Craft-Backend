from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

from products.permissions import IsAdminOrSuperAdmin

from .models import Discount
from .serializers import DiscountSerializer


class DiscountViewSet(viewsets.ModelViewSet):
    queryset = Discount.objects.prefetch_related("products", "categories").all()
    serializer_class = DiscountSerializer
    permission_classes = [IsAuthenticated, IsAdminOrSuperAdmin]
    lookup_field = "pk"
