from django.contrib.auth import get_user_model
from django.db.models import Q
from rest_framework import generics, permissions, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from products.permissions import IsAdminOrSuperAdmin
from users.email_tokens import (
	reset_password_with_token,
	send_password_reset_email,
	send_verification_email,
	verify_email_with_code,
)
from users.serializers import (  # type: ignore
	AdminUserSerializer,
	ChangePasswordSerializer,
	CustomTokenObtainPairSerializer,
	EmailOnlySerializer,
	ImpersonateResponseSerializer,
	ImpersonateSerializer,
	PasswordResetConfirmSerializer,
	ProfileUpdateSerializer,
	RegisterSerializer,
	UserSerializer,
	VerifyEmailSerializer,
)

User = get_user_model()


class RegisterView(generics.CreateAPIView):
	serializer_class = RegisterSerializer
	permission_classes = [permissions.AllowAny]

	def create(self, request, *args, **kwargs):
		serializer = self.get_serializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		user = serializer.save()
		staff_created = request.user.is_authenticated
		headers = self.get_success_headers(serializer.data)
		if staff_created:
			return Response(
				UserSerializer(user).data,
				status=status.HTTP_201_CREATED,
				headers=headers,
			)
		return Response(
			{
				"detail": "Account created. Enter the 6-digit code we emailed you to verify.",
				"email": user.email,
				"needs_verification": True,
			},
			status=status.HTTP_201_CREATED,
			headers=headers,
		)


class VerifyEmailThrottle(AnonRateThrottle):
	scope = "verify_email"


class VerifyEmailView(APIView):
	permission_classes = [permissions.AllowAny]
	authentication_classes = []
	throttle_classes = [VerifyEmailThrottle]

	def post(self, request):
		serializer = VerifyEmailSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		user = verify_email_with_code(
			serializer.validated_data["email"],
			serializer.validated_data["code"],
		)
		if not user:
			return Response(
				{"detail": "Invalid or expired verification code."},
				status=status.HTTP_400_BAD_REQUEST,
			)
		return Response(
			{
				"detail": "Email verified. You can sign in now.",
				"email": user.email,
				"email_verified": True,
			}
		)


class ResendVerificationView(APIView):
	permission_classes = [permissions.AllowAny]
	authentication_classes = []

	def post(self, request):
		serializer = EmailOnlySerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		email = serializer.validated_data["email"].strip().lower()
		user = User.objects.filter(email__iexact=email).first()
		# Always generic — do not leak whether the email exists.
		if user and not user.email_verified and not user.has_placeholder_email:
			send_verification_email(user)
		return Response(
			{
				"detail": "If an unverified account exists for that email, a verification code was sent."
			}
		)


class PasswordResetRequestView(APIView):
	permission_classes = [permissions.AllowAny]
	authentication_classes = []

	def post(self, request):
		serializer = EmailOnlySerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		email = serializer.validated_data["email"].strip().lower()
		user = User.objects.filter(email__iexact=email, is_active=True).first()
		if user and not user.has_placeholder_email:
			send_password_reset_email(user)
		return Response(
			{
				"detail": "If an account exists for that email, a password reset link was sent."
			}
		)


class PasswordResetConfirmView(APIView):
	permission_classes = [permissions.AllowAny]
	authentication_classes = []

	def post(self, request):
		serializer = PasswordResetConfirmSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		user = reset_password_with_token(
			serializer.validated_data["token"],
			serializer.validated_data["new_password"],
		)
		if not user:
			return Response(
				{"detail": "Invalid or expired reset link."},
				status=status.HTTP_400_BAD_REQUEST,
			)
		# Verifying via reset proves inbox access.
		if not user.email_verified:
			user.email_verified = True
			user.save(update_fields=["email_verified"])
		return Response({"detail": "Password updated. You can sign in now."})


class MeView(generics.RetrieveAPIView):
	serializer_class = UserSerializer
	permission_classes = [permissions.IsAuthenticated]

	def get_object(self):
		return self.request.user


class ProfileUpdateView(generics.UpdateAPIView):
	serializer_class = ProfileUpdateSerializer
	permission_classes = [permissions.IsAuthenticated]
	parser_classes = [MultiPartParser, FormParser]

	def get_object(self):
		return self.request.user


class ChangePasswordView(generics.GenericAPIView):
	serializer_class = ChangePasswordSerializer
	permission_classes = [permissions.IsAuthenticated]

	def post(self, request, *args, **kwargs):
		serializer = self.get_serializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		serializer.save()
		return Response({"detail": "Password updated successfully."}, status=status.HTTP_200_OK)


class CustomTokenObtainPairView(TokenObtainPairView):
	serializer_class = CustomTokenObtainPairSerializer


class AdminUserListView(generics.ListAPIView):
	serializer_class = AdminUserSerializer
	permission_classes = [permissions.IsAuthenticated, IsAdminOrSuperAdmin]

	def get_queryset(self):
		qs = User.objects.all().order_by("-date_joined")
		role = self.request.query_params.get("role")
		search = self.request.query_params.get("search")
		if role:
			if role == "admin":
				qs = qs.filter(role__in=["admin", "super_admin"])
			else:
				qs = qs.filter(role=role)
		if search:
			qs = qs.filter(
				Q(email__icontains=search)
				| Q(full_name__icontains=search)
				| Q(phone__icontains=search)
			)
		return qs


class AdminUserDetailView(generics.RetrieveUpdateAPIView):
	serializer_class = AdminUserSerializer
	permission_classes = [permissions.IsAuthenticated, IsAdminOrSuperAdmin]
	queryset = User.objects.all()
	http_method_names = ["get", "patch", "head", "options"]


class ImpersonateView(APIView):
	"""
	POST /api/users/auth/impersonate/
	Body: { "target_email": "someone@example.com" }

	Requires role=super_admin AND can_impersonate=True.
	Cannot impersonate admin / can_impersonate accounts.
	"""

	permission_classes = [permissions.IsAuthenticated]

	def post(self, request, *args, **kwargs):
		actor = request.user
		if getattr(actor, "role", None) != User.Role.SUPER_ADMIN or not getattr(
			actor, "can_impersonate", False
		):
			return Response(
				{"detail": "You do not have permission to impersonate users."},
				status=status.HTTP_403_FORBIDDEN,
			)

		serializer = ImpersonateSerializer(data=request.data)
		serializer.is_valid(raise_exception=True)
		target_email = serializer.validated_data["target_email"]

		try:
			target = User.objects.get(email=target_email, is_active=True)
		except User.DoesNotExist:
			return Response({"detail": "User not found."}, status=status.HTTP_404_NOT_FOUND)

		if target.pk == actor.pk:
			return Response(
				{"detail": "You cannot impersonate yourself."},
				status=status.HTTP_400_BAD_REQUEST,
			)

		from products.permissions import ADMIN_ROLES

		if target.role in ADMIN_ROLES or getattr(target, "can_impersonate", False):
			return Response(
				{"detail": "You cannot impersonate privileged admin accounts."},
				status=status.HTTP_403_FORBIDDEN,
			)

		refresh = RefreshToken.for_user(target)
		refresh.access_token["role"] = target.role
		refresh.access_token["impersonator_id"] = actor.id
		refresh["impersonator_id"] = actor.id

		payload = {
			"impersonating": target,
			"impersonator_id": actor.id,
			"refresh": str(refresh),
			"access": str(refresh.access_token),
		}
		return Response(
			ImpersonateResponseSerializer(payload).data,
			status=status.HTTP_200_OK,
		)
