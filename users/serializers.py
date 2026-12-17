from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from products.permissions import ADMIN_ROLES, role_rank

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "full_name", "phone", "role", "profile_picture", "date_joined", "can_impersonate"]
        read_only_fields = ["id", "role", "date_joined", "can_impersonate"]


class AdminUserSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "full_name",
            "role",
            "profile_picture",
            "phone",
            "has_placeholder_email",
            "is_active",
            "date_joined",
        ]
        read_only_fields = [
            "id",
            "email",
            "full_name",
            "profile_picture",
            "phone",
            "has_placeholder_email",
            "date_joined",
        ]

    def validate(self, attrs):
        request = self.context.get("request")
        instance = self.instance
        if not request or not instance:
            return attrs

        actor = request.user
        actor_rank = role_rank(getattr(actor, "role", None))
        target_rank = role_rank(instance.role)

        if instance.pk == actor.pk:
            if "role" in attrs or "is_active" in attrs:
                raise serializers.ValidationError(
                    {"detail": "You cannot change your own role or active status."}
                )
            return attrs

        if target_rank >= actor_rank:
            raise serializers.ValidationError(
                {"detail": "You cannot modify a user with equal or higher privileges."}
            )

        new_role = attrs.get("role")
        if new_role is not None:
            new_rank = role_rank(new_role)
            if new_rank > actor_rank:
                raise serializers.ValidationError(
                    {"role": "You cannot assign a role higher than your own."}
                )
            # Plain admins may only manage customer/expert roles.
            if actor.role == User.Role.ADMIN and new_role in ADMIN_ROLES:
                raise serializers.ValidationError(
                    {"role": "Only super_admin can assign admin roles."}
                )

        if "is_active" in attrs and target_rank >= actor_rank:
            raise serializers.ValidationError(
                {"is_active": "You cannot change active status for this user."}
            )

        return attrs

    def update(self, instance, validated_data):
        role = validated_data.get("role", instance.role)
        if role in ADMIN_ROLES:
            instance.is_staff = True
        else:
            instance.is_staff = False
        return super().update(instance, validated_data)


class RegisterSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, min_length=8)
    role = serializers.ChoiceField(choices=User.Role.choices, required=False, default=User.Role.CUSTOMER)

    class Meta:
        model = User
        fields = ["id", "email", "full_name", "password", "role"]
        read_only_fields = ["id"]

    def validate_role(self, value):
        request = self.context.get("request")

        if not request or not request.user.is_authenticated:
            if value != User.Role.CUSTOMER:
                raise serializers.ValidationError("Only customer signup is allowed.")
            return value

        actor_role = request.user.role
        if actor_role == User.Role.SUPER_ADMIN:
            return value

        if actor_role == User.Role.ADMIN and value in {User.Role.CUSTOMER, User.Role.EXPERT}:
            return value

        raise serializers.ValidationError("You do not have permission to create this role.")

    def validate_password(self, value):
        validate_password(value)
        return value

    def create(self, validated_data):
        password = validated_data.pop("password")
        user = User.objects.create_user(password=password, **validated_data)
        return user


class ProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["email", "full_name", "profile_picture"]


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate_old_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Old password is incorrect.")
        return value

    def validate_new_password(self, value):
        validate_password(value, self.context["request"].user)
        return value

    def save(self, **kwargs):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save(update_fields=["password"])
        return user


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)
        token["role"] = user.role
        return token

    def validate(self, attrs):
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class ImpersonateSerializer(serializers.Serializer):
    target_email = serializers.EmailField()


class ImpersonateResponseSerializer(serializers.Serializer):
    impersonating = UserSerializer()
    impersonator_id = serializers.IntegerField()
    refresh = serializers.CharField()
    access = serializers.CharField()
