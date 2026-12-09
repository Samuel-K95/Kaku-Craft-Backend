"""Shared DRF helpers for empty-body actions and simple ack responses."""

from rest_framework import serializers


class EmptySerializer(serializers.Serializer):
	"""Documentable no-body POST (expert complete, mark-read, etc.)."""

	def create(self, validated_data):
		return validated_data

	def update(self, instance, validated_data):
		return instance


class AckSerializer(serializers.Serializer):
	ok = serializers.BooleanField(required=False)
	detail = serializers.CharField(required=False, allow_blank=True)
	marked_read = serializers.IntegerField(required=False)
	linked_user = serializers.IntegerField(required=False)
