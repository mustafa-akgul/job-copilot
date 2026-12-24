"""What the extension may rely on, whichever server answers."""

from __future__ import annotations

import time
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from conftest import DATABASES, SERVERS, Api, Server, database_url, token

JOB = {"company": "Acme", "role": "Data Engineer"}
FIELDS = {"id", "company", "role", "url", "status", "filled_at", "notes"}


def moment(text: str) -> datetime:
    """The FastAPI backend leaves the zone out on SQLite. The value is UTC on both servers."""
    parsed = datetime.fromisoformat(text)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def bad_fields(response) -> list[str]:
    assert response.status_code == 422, response.text
    return [item["loc"][-1] for item in response.json()["detail"]]


# -- create -----------------------------------------------------------------------------------
def test_create_returns_the_record(user):
    r = user("POST", json={**JOB, "url": "https://acme.test/1", "notes": "referred"})
    assert r.status_code == 201
    body = r.json()
    assert set(body) == FIELDS
    assert (body["company"], body["role"], body["url"], body["notes"]) == (
        "Acme", "Data Engineer", "https://acme.test/1", "referred")
    assert body["status"] == "applied"
    assert str(uuid.UUID(body["id"])) == body["id"]
    assert abs(datetime.now(UTC) - moment(body["filled_at"])) < timedelta(seconds=30)


def test_optional_fields_default_to_null(user):
    body = user("POST", json=JOB).json()
    assert body["url"] is None and body["notes"] is None


def test_text_is_stored_as_it_was_sent(user):
    sent = {"company": "  Çırağan & Söğüt <b>  ", "role": "Yazılım Mühendisi 🚀", "url": "not a url", "notes": ""}
    body = user("POST", json=sent).json()
    assert {k: body[k] for k in sent} == sent
    assert user("GET").json() == [body]


def test_unknown_fields_are_ignored(user):
    r = user("POST", json={**JOB, "status": "offer", "id": "mine", "user_id": "someone"})
    assert r.status_code == 201
    assert r.json()["status"] == "applied" and r.json()["id"] != "mine"


@pytest.mark.parametrize("change, field", [
    ({"company": None}, "company"), ({"company": ""}, "company"), ({"company": "x" * 201}, "company"),
    ({"company": 5}, "company"), ({"company": True}, "company"), ({"role": ["a"]}, "role"),
    ({"role": "x" * 201}, "role"), ({"url": "x" * 2001}, "url"), ({"notes": "x" * 2001}, "notes")])
def test_create_names_the_bad_field(user, change, field):
    assert bad_fields(user("POST", json={**JOB, **change})) == [field]
    assert user("GET").json() == []


def test_create_reports_every_missing_field(user):
    assert sorted(bad_fields(user("POST", json={}))) == ["company", "role"]


def test_longest_allowed_values(user):
    body = {"company": "ş" * 200, "role": "r" * 200, "url": "u" * 2000, "notes": "n" * 2000}
    assert user("POST", json=body).status_code == 201


@pytest.mark.parametrize("content, kind", [
    (b"{broken", "application/json"), (b"", "application/json"), (b"[1]", "application/json"),
    (b'"text"', "application/json"), (b"company=Acme&role=x", "application/x-www-form-urlencoded")])
def test_a_body_that_is_not_a_json_object(user, content, kind):
    assert user("POST", content=content, headers={"Content-Type": kind}).status_code == 422


# -- list -------------------------------------------------------------------------------------
def test_list_is_empty_at_first(user):
    r = user("GET")
    assert (r.status_code, r.json()) == (200, [])


def test_list_is_newest_first_and_honours_the_limit(user):
    for n in range(4):
        user("POST", json={**JOB, "role": f"job {n}"})
        time.sleep(0.005)
    assert [a["role"] for a in user("GET").json()] == ["job 3", "job 2", "job 1", "job 0"]
    assert [a["role"] for a in user("GET", "?limit=2").json()] == ["job 3", "job 2"]
    assert user("GET", "?limit=0").json() == []
    assert len(user("GET", "?limit=9999").json()) == 4


def test_list_stops_at_50_by_default_and_200_at_most(user):
    for n in range(203):
        assert user("POST", json={**JOB, "role": f"job {n}"}).status_code == 201
    assert len(user("GET").json()) == 50
    assert len(user("GET", "?limit=1000").json()) == 200


def test_limit_must_be_a_number(user):
    assert bad_fields(user("GET", "?limit=many")) == ["limit"]


# -- update -----------------------------------------------------------------------------------
@pytest.mark.parametrize("status", ["applied", "screening", "interview", "offer", "rejected", "withdrawn"])
def test_every_status_can_be_set(user, status):
    app_id = user("POST", json=JOB).json()["id"]
    r = user("PATCH", f"/{app_id}", json={"status": status})
    assert (r.status_code, r.json()["status"]) == (200, status)


def test_update_changes_only_what_was_sent(user):
    before = user("POST", json={**JOB, "notes": "keep me"}).json()
    after = user("PATCH", f"/{before['id']}", json={"status": "interview"}).json()
    assert after == {**before, "status": "interview"}
    assert user("GET").json() == [after]


def test_null_leaves_a_field_and_empty_text_clears_the_notes(user):
    before = user("POST", json={**JOB, "notes": "keep me"}).json()
    path = f"/{before['id']}"
    assert user("PATCH", path, json={"notes": None, "status": None}).json() == before
    assert user("PATCH", path, json={}).json() == before
    assert user("PATCH", path, json={"notes": ""}).json() == {**before, "notes": ""}


def test_company_cannot_be_changed(user):
    before = user("POST", json=JOB).json()
    assert user("PATCH", f"/{before['id']}", json={"company": "Other"}).json() == before


@pytest.mark.parametrize("change, field", [({"status": "hired"}, "status"), ({"status": ""}, "status"),
                                           ({"status": 1}, "status"), ({"notes": "x" * 2001}, "notes"),
                                           ({"notes": 7}, "notes")])
def test_a_bad_update_changes_nothing(user, change, field):
    before = user("POST", json=JOB).json()
    assert bad_fields(user("PATCH", f"/{before['id']}", json=change)) == [field]
    assert user("GET").json() == [before]


# -- delete -----------------------------------------------------------------------------------
def test_delete_removes_the_record_once(user):
    keep, drop = (user("POST", json={**JOB, "role": r}).json() for r in ("keep", "drop"))
    r = user("DELETE", f"/{drop['id']}")
    assert (r.status_code, r.content) == (204, b"")
    assert user("GET").json() == [keep]
    assert user("DELETE", f"/{drop['id']}").status_code == 404


# -- who may do what --------------------------------------------------------------------------
@pytest.mark.parametrize("app_id", ["does-not-exist", "%27%20OR%201=1--", "x" * 300])
def test_a_missing_record_is_404(user, app_id):
    for method, kw in (("PATCH", {"json": {"status": "offer"}}), ("DELETE", {})):
        r = user(method, f"/{app_id}", **kw)
        assert (r.status_code, r.json()) == (404, {"detail": "Application not found"})


def test_another_users_record_looks_missing(user, other_user):
    mine = user("POST", json=JOB).json()
    assert other_user("GET").json() == []
    assert other_user("PATCH", f"/{mine['id']}", json={"status": "rejected"}).status_code == 404
    assert other_user("DELETE", f"/{mine['id']}").status_code == 404
    assert user("GET").json() == [mine]


CALLS = [("GET", "", {}), ("POST", "", {"json": JOB}), ("PATCH", "/x", {"json": {}}), ("DELETE", "/x", {})]


@pytest.mark.parametrize("method, path, kw", CALLS)
def test_no_token_no_answer(server, method, path, kw):
    for auth in (None, "", "Basic abc", "Bearer", "Bearer x"):
        r = Api(server, auth)(method, path, **kw)
        assert r.status_code == 401, auth
        assert isinstance(r.json()["detail"], str)


def test_only_a_valid_token_is_accepted(server):
    import jwt

    now = int(time.time())
    refused = {
        "expired": token("u", exp=now - 60), "other audience": token("u", aud="anon"), "no subject": token(None),
        "other secret": jwt.encode({"aud": "authenticated", "sub": "u", "exp": now + 60}, "y" * 36, "HS256"),
        "unsigned": jwt.encode({"aud": "authenticated", "sub": "u", "exp": now + 60}, None, "none"),
        "other algorithm": jwt.encode({"aud": "authenticated", "sub": "u", "exp": now + 60},
                                      "contract-test-secret-with-32-bytes!!" * 2, "HS512"),
        "development token": "local-only", "not a token": "abc.def.ghi"}
    for why, value in refused.items():
        assert Api(server, f"Bearer {value}")("GET").status_code == 401, why
    assert Api(server, f"bearer {token('u')}")("GET").status_code == 200        # the scheme has no case


def test_the_token_is_checked_before_the_body(server):
    assert Api(server, None)("POST", json={}).status_code == 401


# -- the browser ------------------------------------------------------------------------------
@pytest.mark.parametrize("origin, allowed", [
    ("chrome-extension://" + "a" * 32, True), ("http://localhost:1012", True),
    ("https://evil.test", False), ("http://localhost.evil.test", False), ("chrome-extension://short", False)])
def test_cross_origin_rules(server, user, origin, allowed):
    ask = {"Origin": origin, "Access-Control-Request-Method": "PATCH",
           "Access-Control-Request-Headers": "authorization,content-type"}
    preflight = Api(server, None)("OPTIONS", "/x", headers=ask)
    answer = user("GET", headers={"Origin": origin})
    for r in (preflight, answer):
        assert r.headers.get("access-control-allow-origin") == (origin if allowed else None)
    if allowed:
        assert preflight.status_code == 200
        assert "PATCH" in preflight.headers["access-control-allow-methods"]
        assert "authorization" in preflight.headers["access-control-allow-headers"].lower()
        assert answer.headers["access-control-allow-credentials"] == "true"


def test_unsupported_method(user):
    assert user("PUT", json=JOB).status_code == 405


# -- both at once -----------------------------------------------------------------------------
@pytest.mark.parametrize("kind", DATABASES)
def test_the_two_servers_can_share_one_database(tmp_path, kind):
    """FastAPI creates the table first. Django adopts it, and each sees what the other wrote."""
    url = database_url(kind, tmp_path)
    running = []
    try:
        for name in SERVERS:
            running.append(Server(name, url, tmp_path / f"{name}.log"))
        auth = f"Bearer {token('shared-user')}"
        fast, django = (Api(s, auth) for s in running)
        a = fast("POST", json={**JOB, "role": "from fastapi"}).json()
        time.sleep(0.01)
        b = django("POST", json={**JOB, "role": "from django"}).json()
        for api in (fast, django):
            assert [r["id"] for r in api("GET").json()] == [b["id"], a["id"]]
        assert moment(django("GET").json()[1]["filled_at"]) == moment(a["filled_at"])
        assert django("PATCH", f"/{a['id']}", json={"status": "offer"}).status_code == 200
        assert fast("DELETE", f"/{b['id']}").status_code == 204
        assert [(r["id"], r["status"]) for r in fast("GET").json()] == [(a["id"], "offer")]
    finally:
        for s in running:
            s.stop()
