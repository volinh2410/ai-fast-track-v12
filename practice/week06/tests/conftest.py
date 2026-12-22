"""Dua practice/week06 vao sys.path; moi test dung Postgres va xoa bang w6."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["JIRA_INPROCESS"] = "1"
os.environ["W6_USE_LLM"] = "0"
os.environ["W6_ALLOW_INJECT"] = "1"

WEEK06 = Path(__file__).resolve().parents[1]
ROOT = WEEK06.parent.parent
if str(WEEK06) not in sys.path:
    sys.path.insert(0, str(WEEK06))
if str(ROOT) not in sys.path:
    sys.path.append(str(ROOT))

import pytest
from fastapi.testclient import TestClient

import main
from store import Store


@pytest.fixture
def db(monkeypatch):
    store = Store()
    store.reset()
    monkeypatch.setattr(main, "store", store)
    yield store
    store.reset()


@pytest.fixture
def client(db):
    return TestClient(main.app)
