"""Starts the real servers and talks to them over HTTP. A test never knows which one it is using.

    pytest apps/contract-tests                                  # both servers on SQLite
    CONTRACT_POSTGRES_URL=postgresql://user:pw@host:5432/db pytest apps/contract-tests

With the variable set, both servers run on that PostgreSQL database as well. The tests drop and
recreate its `public` schema, so give them a database of their own.
"""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

import httpx
import jwt
import pytest

APPS = Path(__file__).resolve().parent.parent
SECRET = "contract-test-secret-with-32-bytes!!"
POSTGRES = os.environ.get("CONTRACT_POSTGRES_URL", "")
DATABASES = ["sqlite", *(["postgres"] if POSTGRES else [])]

SERVERS = {
    "fastapi": (APPS / "backend", "job_copilot_api.main:app"),
    "django": (APPS / "backend-django", "jobtracker.asgi:application"),
}


def token(sub: str | None, **claims: object) -> str:
    body: dict[str, object] = {"aud": "authenticated", "exp": int(time.time()) + 600, **claims}
    if sub is not None:
        body["sub"] = sub
    return jwt.encode(body, SECRET, algorithm="HS256")


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def database_url(kind: str, folder: Path) -> str:
    if kind == "sqlite":
        return f"sqlite+aiosqlite:///{(folder / 'contract.db').as_posix()}"
    import psycopg

    with psycopg.connect(POSTGRES, autocommit=True) as conn:
        conn.execute("DROP SCHEMA public CASCADE")
        conn.execute("CREATE SCHEMA public")
    return POSTGRES.replace("postgresql://", "postgresql+asyncpg://", 1)


class Server:
    def __init__(self, name: str, url: str, log: Path, secret: str = SECRET) -> None:
        folder, app = SERVERS[name]
        self.name, self.port = name, free_port()
        env = {**os.environ, "JOB_COPILOT_DATABASE_URL": url, "JOB_COPILOT_SUPABASE_JWT_SECRET": secret,
               "JOB_COPILOT_DEV_TOKEN": "local-only"}
        if name == "django":
            subprocess.run([sys.executable, "manage.py", "migrate", "--fake-initial", "--verbosity", "0"],
                           cwd=folder, env=env, check=True)
        self.log = log.open("w")
        self.process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", app, "--port", str(self.port), "--log-level", "warning"],
            cwd=folder, env=env, stdout=self.log, stderr=subprocess.STDOUT)
        self.base = f"http://127.0.0.1:{self.port}"
        for _ in range(150):
            if self.process.poll() is not None:
                break
            try:
                httpx.get(self.base, timeout=1)
                return
            except httpx.TransportError:
                time.sleep(0.1)
        self.stop()
        raise RuntimeError(f"{name} did not start:\n{log.read_text()}")

    def stop(self) -> None:
        self.process.terminate()
        self.process.wait(timeout=10)
        self.log.close()


@dataclass
class Api:
    """One user talking to one server."""

    server: Server
    auth: str | None

    def __call__(self, method: str, path: str = "", **kw) -> httpx.Response:
        headers = {**({"Authorization": self.auth} if self.auth else {}), **kw.pop("headers", {})}
        return httpx.request(method, f"{self.server.base}/api/v1/applications{path}", headers=headers, timeout=10, **kw)


@pytest.fixture(scope="session", params=[f"{s}-{d}" for d in DATABASES for s in SERVERS])
def server(request, tmp_path_factory) -> Iterator[Server]:
    name, kind = request.param.split("-")
    folder = tmp_path_factory.mktemp(request.param)
    running = Server(name, database_url(kind, folder), folder / "server.log")
    yield running
    running.stop()


@pytest.fixture
def user(server) -> Api:
    """A new user for every test, so no test sees the records of another."""
    return Api(server, f"Bearer {token(str(uuid.uuid4()))}")


@pytest.fixture
def other_user(server) -> Api:
    return Api(server, f"Bearer {token(str(uuid.uuid4()))}")
