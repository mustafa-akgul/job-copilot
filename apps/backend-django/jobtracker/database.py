"""Turns the SQLAlchemy URL the FastAPI backend uses into a Django database entry."""

from __future__ import annotations

from urllib.parse import parse_qsl, unquote, urlsplit


def from_url(url: str) -> dict[str, object]:
    parts = urlsplit(url)
    kind = parts.scheme.split("+", 1)[0]               # sqlite+aiosqlite -> sqlite
    if kind == "sqlite":
        # sqlite:///relative.db and sqlite:////absolute.db, plus sqlite:///C:/file.db on Windows
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": unquote(parts.path[1:]) or ":memory:"}
    if kind in ("postgresql", "postgres"):
        return {"ENGINE": "django.db.backends.postgresql", "NAME": unquote(parts.path.lstrip("/")),
                "USER": unquote(parts.username or ""), "PASSWORD": unquote(parts.password or ""),
                "HOST": parts.hostname or "", "PORT": str(parts.port or ""),
                "OPTIONS": dict(parse_qsl(parts.query))}
    raise ValueError(f"unsupported database URL scheme: {parts.scheme}")
