"""Cau hinh tuan 6: weekly report + PM approval (F03, F04)."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

WEEK06 = Path(__file__).resolve().parent
ROOT = WEEK06.parent.parent
DOCS_MANIFEST = ROOT / "data" / "documents" / "manifest.json"
OUTPUT_DIR = WEEK06 / "output"
PROMPT_FILE = WEEK06 / "prompts.md"

load_dotenv(ROOT / ".env")

OPENAI_API_KEY = (os.getenv("OPENAI_API_KEY") or "").strip()
OPENAI_MODEL = (os.getenv("OPENAI_MODEL") or "").strip()
OPENAI_BASE_URL = (os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").strip()

MOCK_JIRA_URL = (os.getenv("MOCK_JIRA_URL") or "http://127.0.0.1:8001").rstrip("/")
MOCK_JIRA_TIMEOUT = float(os.getenv("MOCK_JIRA_TIMEOUT") or "8")
JIRA_RETRIES = int(os.getenv("W6_JIRA_RETRIES") or os.getenv("MOCK_JIRA_RETRIES") or "3")
DATABASE_URL = (
    os.getenv("DATABASE_URL")
    or "postgresql://training:training@127.0.0.1:5433/aibootcamp"
).strip()

# Tool tuan 5 mac dinh goi :8001. Demo tuan 6 dung mock trong process neu chua set.
if not (os.getenv("JIRA_INPROCESS") or "").strip():
    os.environ["JIRA_INPROCESS"] = "1"

PROMPT_VERSION = (os.getenv("W6_PROMPT_VERSION") or "W6-prompt-v1").strip()
PROJECTS = ("ALPHA", "BETA", "GAMMA")
DOC_PREFIXES = ("REQ", "TEC", "PM")

# Due date muon nhat trong fixture la 2026-12-02.
_AS_OF = (os.getenv("SPRINT_AS_OF") or "").strip()
SPRINT_AS_OF = date.fromisoformat(_AS_OF) if _AS_OF else date.today()


def jira_inprocess() -> bool:
    return (os.getenv("JIRA_INPROCESS") or "1").strip() not in ("0", "false", "False")


def use_llm() -> bool:
    return (os.getenv("W6_USE_LLM") or "0").strip() not in ("0", "false", "False")


def allow_inject() -> bool:
    return (os.getenv("W6_ALLOW_INJECT") or "0").strip() not in ("0", "false", "False")
