"""Errors in the shape the extension already understands: FastAPI's `detail` list with status 422."""

from __future__ import annotations

from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler


def _items(errors, place: tuple[str, ...]) -> list[dict[str, object]]:
    out = []
    for field, messages in errors.items():
        where = place if field == "non_field_errors" else (*place, field)
        out += [{"type": m.code, "loc": list(where), "msg": str(m)} for m in messages]
    return out


def handler(exc: Exception, context: dict) -> Response | None:
    if isinstance(exc, exceptions.ValidationError):
        place = getattr(exc, "place", "body")
        return Response({"detail": _items(exc.detail, (place,))}, status.HTTP_422_UNPROCESSABLE_ENTITY)
    if isinstance(exc, (exceptions.ParseError, exceptions.UnsupportedMediaType)):
        item = {"type": exc.default_code, "loc": ["body"], "msg": str(exc.detail)}
        return Response({"detail": [item]}, status.HTTP_422_UNPROCESSABLE_ENTITY)
    return exception_handler(exc, context)
