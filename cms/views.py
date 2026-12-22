from rest_framework import generics, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle
from rest_framework.views import APIView

from products.permissions import ADMIN_ROLES, IsAdminOrSuperAdmin

from .analytics import build_analytics
from .models import FAQEntry, SiteContent
from .rag import answer_question
from .serializers import (
	AnalyticsQuerySerializer,
	AnalyticsResponseSerializer,
	FAQEntrySerializer,
	RAGAnswerSerializer,
	RAGQuerySerializer,
	SiteContentSerializer,
)


class FAQAskAnonThrottle(AnonRateThrottle):
	scope = "faq_ask"


class FAQAskUserThrottle(UserRateThrottle):
	scope = "faq_ask"


class SiteContentListCreateView(generics.ListCreateAPIView):
	parser_classes = [MultiPartParser, FormParser, JSONParser]
	serializer_class = SiteContentSerializer

	def get_permissions(self):
		if self.request.method == "GET":
			return [AllowAny()]
		return [IsAdminOrSuperAdmin()]

	def get_queryset(self):
		qs = SiteContent.objects.all()
		section = self.request.query_params.get("section")
		if section:
			qs = qs.filter(section=section)
		if self.request.method == "GET" and getattr(
			self.request.user, "role", None
		) not in ADMIN_ROLES:
			qs = qs.filter(is_published=True)
		return qs


class SiteContentDetailView(generics.RetrieveUpdateDestroyAPIView):
	parser_classes = [MultiPartParser, FormParser, JSONParser]
	serializer_class = SiteContentSerializer
	lookup_field = "key"

	def get_permissions(self):
		if self.request.method == "GET":
			return [AllowAny()]
		return [IsAdminOrSuperAdmin()]

	def get_queryset(self):
		qs = SiteContent.objects.all()
		if self.request.method == "GET" and getattr(
			self.request.user, "role", None
		) not in ADMIN_ROLES:
			qs = qs.filter(is_published=True)
		return qs


class FAQListCreateView(generics.ListCreateAPIView):
	serializer_class = FAQEntrySerializer

	def get_permissions(self):
		if self.request.method == "GET":
			return [AllowAny()]
		return [IsAdminOrSuperAdmin()]

	def get_queryset(self):
		qs = FAQEntry.objects.all()
		if self.request.method == "GET" and getattr(
			self.request.user, "role", None
		) not in ADMIN_ROLES:
			qs = qs.filter(is_active=True)
		return qs


class FAQDetailView(generics.RetrieveUpdateDestroyAPIView):
	serializer_class = FAQEntrySerializer
	queryset = FAQEntry.objects.all()
	permission_classes = [IsAdminOrSuperAdmin]


class AnalyticsView(APIView):
	permission_classes = [IsAdminOrSuperAdmin]

	def get(self, request):
		query = AnalyticsQuerySerializer(data=request.query_params)
		query.is_valid(raise_exception=True)
		payload = build_analytics(request.query_params)
		return Response(AnalyticsResponseSerializer(payload).data)


class RAGAskView(APIView):
	permission_classes = [AllowAny]
	throttle_classes = [FAQAskAnonThrottle, FAQAskUserThrottle]

	def post(self, request):
		serializer = RAGQuerySerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		role = None
		user = getattr(request, "user", None)
		if user is not None and getattr(user, "is_authenticated", False):
			role = getattr(user, "role", None)
		result = answer_question(
			serializer.validated_data["question"],
			history=serializer.validated_data.get("history") or [],
			role=role,
			user=user if role else None,
		)
		return Response(RAGAnswerSerializer(result).data, status=status.HTTP_200_OK)
