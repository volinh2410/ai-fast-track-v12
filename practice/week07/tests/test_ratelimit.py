import uuid

import psycopg
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import ratelimit
from config import DATABASE_URL
from conftest import login


@pytest.fixture(autouse=True)
def clean_buckets(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("W7_RATE_AI_PER_MIN", "100")
    ratelimit.enforce("ai", uuid.uuid4().hex)
    with psycopg.connect(DATABASE_URL) as conn:
        conn.execute("DELETE FROM w7_rate_limits")
    monkeypatch.setenv("W7_RATE_AI_PER_MIN", "0")


def test_login_is_limited_per_ip(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("W7_RATE_LOGIN_PER_MIN", "1")
    body = {"username": "pm-alpha", "password": "wrong"}
    # Ba lan goi: du de vuot gioi han ke ca khi sang phut moi giua chung.
    replies = [client.post("/auth/login", json=body) for _ in range(3)]
    limited = [res for res in replies if res.status_code == 429]
    assert replies[0].status_code == 401
    assert limited
    assert 1 <= int(limited[0].headers["retry-after"]) <= 60


def test_ai_limit_is_per_user(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    alpha, beta = login(client, "pm-alpha"), login(client, "pm-beta")
    monkeypatch.setenv("W7_RATE_AI_PER_MIN", "1")
    ask = {"question": "What is OPENAI_API_KEY?"}
    codes = [client.post("/ask", headers=alpha, json=ask).status_code for _ in range(3)]
    assert codes[0] == 403
    assert 429 in codes
    assert client.post("/ask", headers=beta, json=ask).status_code == 403
    assert client.get("/reports", headers=alpha).status_code == 200


def test_zero_disables_and_db_error_fails_open(monkeypatch: pytest.MonkeyPatch):
    who = uuid.uuid4().hex
    for _ in range(5):
        ratelimit.enforce("ai", who)
    monkeypatch.setenv("W7_RATE_AI_PER_MIN", "1")

    def broken(*_args):
        raise psycopg.OperationalError("db down")

    monkeypatch.setattr(ratelimit, "_count", broken)
    for _ in range(5):
        ratelimit.enforce("ai", who)


def test_counter_blocks_after_limit(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("W7_RATE_AI_PER_MIN", "3")
    monkeypatch.setattr(ratelimit.time, "time", lambda: 1_900_000_000)
    who = uuid.uuid4().hex
    for _ in range(3):
        ratelimit.enforce("ai", who)
    with pytest.raises(HTTPException) as err:
        ratelimit.enforce("ai", who)
    assert err.value.status_code == 429
