from rest_framework import serializers

from .models import FAQEntry, SiteContent


class SiteContentSerializer(serializers.ModelSerializer):
	class Meta:
		model = SiteContent
		fields = [
			"id",
			"key",
			"section",
			"title",
			"body",
			"data",
			"image",
			"is_published",
			"sort_order",
			"updated_at",
			"created_at",
		]
		read_only_fields = ["id", "updated_at", "created_at"]


class FAQEntrySerializer(serializers.ModelSerializer):
	class Meta:
		model = FAQEntry
		fields = ["id", "question", "answer", "keywords", "is_active", "updated_at"]
		read_only_fields = ["id", "updated_at"]


class RAGHistoryTurnSerializer(serializers.Serializer):
	role = serializers.ChoiceField(choices=["user", "assistant"])
	content = serializers.CharField(max_length=2000)


class RAGQuerySerializer(serializers.Serializer):
	question = serializers.CharField(max_length=500)
	history = RAGHistoryTurnSerializer(many=True, required=False, default=list)


class RAGMatchSerializer(serializers.Serializer):
	id = serializers.IntegerField()
	question = serializers.CharField()
	answer = serializers.CharField()
	score = serializers.FloatField()
	title = serializers.CharField(required=False, allow_blank=True)
	snippet = serializers.CharField(required=False, allow_blank=True)


class RAGAnswerSerializer(serializers.Serializer):
	answer = serializers.CharField()
	matches = RAGMatchSerializer(many=True)


class AnalyticsQuerySerializer(serializers.Serializer):
	range = serializers.ChoiceField(
		choices=["weekly", "monthly", "yearly", "custom"],
		required=False,
		default="monthly",
	)
	start = serializers.DateField(required=False, allow_null=True)
	end = serializers.DateField(required=False, allow_null=True)


class AnalyticsTotalsSerializer(serializers.Serializer):
	orders = serializers.IntegerField()
	completed_orders = serializers.IntegerField()
	revenue = serializers.CharField()
	pending_custom_orders = serializers.IntegerField()


class AnalyticsTimeseriesPointSerializer(serializers.Serializer):
	bucket = serializers.CharField(allow_null=True)
	orders = serializers.IntegerField()
	revenue = serializers.CharField()


class AnalyticsPopularProductSerializer(serializers.Serializer):
	id = serializers.IntegerField()
	name = serializers.CharField()
	slug = serializers.CharField()
	sold_count = serializers.IntegerField()
	price = serializers.DecimalField(max_digits=10, decimal_places=2)


class AnalyticsResponseSerializer(serializers.Serializer):
	range = serializers.CharField()
	start = serializers.CharField()
	end = serializers.CharField()
	totals = AnalyticsTotalsSerializer()
	timeseries = AnalyticsTimeseriesPointSerializer(many=True)
	popular_products = AnalyticsPopularProductSerializer(many=True)
