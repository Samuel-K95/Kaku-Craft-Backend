from django.contrib import admin

from .models import Discount


@admin.register(Discount)
class DiscountAdmin(admin.ModelAdmin):
    list_display = ["name", "percent", "applies_to_all", "is_active", "starts_at", "ends_at"]
    list_filter = ["is_active", "applies_to_all"]
    search_fields = ["name"]
    filter_horizontal = ["products", "categories"]
