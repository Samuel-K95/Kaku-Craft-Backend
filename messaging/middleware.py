from urllib.parse import parse_qs, unquote

from channels.db import database_sync_to_async
from channels.middleware import BaseMiddleware
from django.contrib.auth.models import AnonymousUser


@database_sync_to_async
def _user_from_token(token):
	from django.contrib.auth import get_user_model
	from rest_framework_simplejwt.tokens import AccessToken

	User = get_user_model()
	try:
		access = AccessToken(token)
		return User.objects.get(pk=access["user_id"])
	except Exception:
		return AnonymousUser()


def _token_from_scope(scope) -> str | None:
	# Preferred: Sec-WebSocket-Protocol: kaku-jwt, <token>
	for header_name, header_value in scope.get("headers", []):
		if header_name == b"sec-websocket-protocol":
			parts = [p.strip() for p in header_value.decode().split(",")]
			if len(parts) >= 2 and parts[0] == "kaku-jwt":
				return unquote(parts[1])
			# Some browsers pass protocols without preserving order carefully;
			# accept a single protocol that looks like a JWT.
			for part in parts:
				if part and part != "kaku-jwt" and part.count(".") >= 2:
					return unquote(part)

	# Fallback (legacy): ?token=
	query = parse_qs(scope.get("query_string", b"").decode())
	token_list = query.get("token") or []
	if token_list:
		return token_list[0]
	return None


class JwtAuthMiddleware(BaseMiddleware):
	async def __call__(self, scope, receive, send):
		token = _token_from_scope(scope)
		if token:
			scope["user"] = await _user_from_token(token)
		elif "user" not in scope:
			scope["user"] = AnonymousUser()

		async def send_with_protocol(message):
			# Echo accepted subprotocol when using protocol-based auth.
			if message["type"] == "websocket.accept" and token:
				message = {**message, "subprotocol": "kaku-jwt"}
			await send(message)

		return await super().__call__(scope, receive, send_with_protocol)


def JwtAuthMiddlewareStack(inner):
	return JwtAuthMiddleware(inner)
