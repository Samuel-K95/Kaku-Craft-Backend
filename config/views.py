from django.db import connection
from django.http import JsonResponse


def health(_request):
	"""Liveness/readiness probe for Docker and Azure Container Apps."""
	try:
		connection.ensure_connection()
	except Exception:
		return JsonResponse({"ok": False, "service": "kaku-api"}, status=503)
	return JsonResponse({"ok": True, "service": "kaku-api"})
