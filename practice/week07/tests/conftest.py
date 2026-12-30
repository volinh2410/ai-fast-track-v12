"""Dua practice/week07 va repo root vao sys.path."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["JIRA_INPROCESS"] = "1"
os.environ["W6_USE_LLM"] = "0"
os.environ["W6_ALLOW_INJECT"] = "1"
os.environ["W7_ALLOW_INJECT"] = "1"
os.environ["W7_ENABLE_PROBE"] = "1"
os.environ["W7_RATE_LOGIN_PER_MIN"] = "0"
os.environ["W7_RATE_AI_PER_MIN"] = "0"

WEEK07 = Path(__file__).resolve().parents[1]
ROOT = WEEK07.parent.parent
if str(WEEK07) not in sys.path:
    sys.path.insert(0, str(WEEK07))
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

import pytest
from fastapi.testclient import TestClient

import main
from backends import reset_reports


@pytest.fixture
def client():
    return TestClient(main.app)


@pytest.fixture
def report_client():
    reset_reports()
    return TestClient(main.app)


def login(client: TestClient, username: str = "pm-alpha", password: str | None = None) -> dict[str, str]:
    defaults = {
        "pm-alpha": "training-alpha",
        "pm-beta": "training-beta",
        "pm-gamma": "training-gamma",
        "lead": "training-lead",
    }
    res = client.post(
        "/auth/login",
        json={"username": username, "password": password or defaults[username]},
    )
    assert res.status_code == 200, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
