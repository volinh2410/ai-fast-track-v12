"""Cau hinh tuan 5: Jira Analysis Agent (F02)."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

WEEK05 = Path(__file__).resolve().parent
ROOT = WEEK05.parent.parent
GOLD_PATH = ROOT / "data" / "evaluation" / "agent_cases.json"
ISSUES_PATH = ROOT / "data" / "jira" / "issues.json"
PROMPT_FILE = WEEK05 / "prompts.md"
OUTPUT_DIR = WEEK05 / "output"

load_dotenv(ROOT / ".env")

OPENAI_API_KEY = (os.getenv("OPENAI_API_KEY") or "").strip()
OPENAI_MODEL = (os.getenv("OPENAI_MODEL") or "").strip()
OPENAI_BASE_URL = (os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").strip()

MOCK_JIRA_URL = (os.getenv("MOCK_JIRA_URL") or "http://127.0.0.1:8001").rstrip("/")
MOCK_JIRA_TIMEOUT = float(os.getenv("MOCK_JIRA_TIMEOUT") or "8")
MOCK_JIRA_RETRIES = int(os.getenv("MOCK_JIRA_RETRIES") or "3")
JIRA_INPROCESS = (os.getenv("JIRA_INPROCESS") or "0").strip() not in ("0", "false", "False")

PROMPT_VERSION = (os.getenv("W5_PROMPT_VERSION") or "W5-prompt-v2").strip()
PROJECTS = ("ALPHA", "BETA", "GAMMA")

# Fixture due date muon nhat la 2026-12-02. Default = hom nay de demo F02 on dinh.
_AS_OF = (os.getenv("SPRINT_AS_OF") or "").strip()
SPRINT_AS_OF = date.fromisoformat(_AS_OF) if _AS_OF else date.today()
