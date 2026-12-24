"""Bearer token -> user id, with the same two modes as the FastAPI backend: Supabase JWTs when the
secret is set, one fixed development token when it is not."""

from __future__ import annotations

import hmac
from dataclasses import dataclass

import jwt
from django.conf import settings
from rest_framework.authentication import BaseAuthentication
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import BasePermission


@dataclass(frozen=True)
class Caller:
    user_id: str


def user_from_jwt(token: str) -> str:
    try:
        claims = jwt.decode(token, settings.SUPABASE_JWT_SECRET, algorithms=["HS256"], audience="authenticated")
    except jwt.InvalidTokenError:
        raise AuthenticationFailed("Token verification failed") from None
    if not claims.get("sub"):
        raise AuthenticationFailed("Token has no sub claim")
    return str(claims["sub"])


class BearerAuthentication(BaseAuthentication):
    def authenticate(self, request):
        scheme, _, token = request.headers.get("Authorization", "").partition(" ")
        if scheme.lower() != "bearer":
            raise AuthenticationFailed("Missing bearer token")
        token = token.strip()
        if settings.SUPABASE_JWT_SECRET:
            return Caller(user_from_jwt(token)), token
        if hmac.compare_digest(token.encode(), settings.DEV_TOKEN.encode()):
            return Caller("dev-user"), token
        raise AuthenticationFailed("Invalid token")

    def authenticate_header(self, request) -> str:
        return "Bearer"                      # without it DRF answers 403 where the contract says 401


class IsCaller(BasePermission):
    def has_permission(self, request, view) -> bool:
        return isinstance(request.user, Caller)
