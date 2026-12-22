from rest_framework import serializers

from .models import Notification, TelegramLink


class NotificationSerializer(serializers.ModelSerializer):
	class Meta:
		model = Notification
		fields = ["id", "event", "title", "body", "payload", "is_read", "created_at"]
		read_only_fields = fields


class TelegramChatSerializer(serializers.Serializer):
	id = serializers.IntegerField(required=False, allow_null=True)


class TelegramMessageSerializer(serializers.Serializer):
	text = serializers.CharField(required=False, allow_blank=True, default="")
	chat = TelegramChatSerializer(required=False, default=dict)


class TelegramWebhookSerializer(serializers.Serializer):
	"""Tolerant Telegram Update shape — extra keys are ignored."""

	message = TelegramMessageSerializer(required=False, default=dict)

	def to_internal_value(self, data):
		# Telegram payloads are loose; accept non-dict roots without hard failure.
		if not isinstance(data, dict):
			return {"message": {"text": "", "chat": {}}}
		return super().to_internal_value(data)


class TelegramLinkSerializer(serializers.ModelSerializer):
	bot_username = serializers.SerializerMethodField()
	deep_link = serializers.SerializerMethodField()

	class Meta:
		model = TelegramLink
		fields = [
			"link_token",
			"telegram_chat_id",
			"is_active",
			"linked_at",
			"bot_username",
			"deep_link",
		]
		read_only_fields = fields

	def get_bot_username(self, obj):
		from .services import resolve_telegram_bot_username

		return resolve_telegram_bot_username()

	def get_deep_link(self, obj):
		from .services import resolve_telegram_bot_username

		username = resolve_telegram_bot_username()
		if not username:
			return ""
		return f"https://t.me/{username}?start={obj.link_token}"
