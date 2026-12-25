"""Cau hinh tuan 7: auth, staging gateway, telemetry."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

WEEK07 = Path(__file__).resolve().parent
ROOT = WEEK07.parent.parent
OUTPUT_DIR = WEEK07 / "output"
SECURITY_GOLD = ROOT / "data" / "evaluation" / "security_cases.json"
ISSUES_PATH = ROOT / "data" / "jira" / "issues.json"

load_dotenv(ROOT / ".env")

OPENAI_API_KEY = (os.getenv("OPENAI_API_KEY") or "").strip()
OPENAI_MODEL = (os.getenv("OPENAI_MODEL") or "").strip()
DATABASE_URL = (
    os.getenv("DATABASE_URL")
    or "postgresql://training:training@127.0.0.1:5433/aibootcamp"
).strip()

JWT_SECRET = (os.getenv("W7_JWT_SECRET") or "training-week07-local-only").strip()
JWT_TTL_SECONDS = int(os.getenv("W7_JWT_TTL_SECONDS") or str(8 * 3600))
PROMPT_VERSION = (os.getenv("W7_PROMPT_VERSION") or "W7-gateway-v1").strip()

# Gia uoc tinh khi upstream khong tra usage. Chi de telemetry, khong phai hoa don.
COST_PER_1K_INPUT = float(os.getenv("W7_COST_PER_1K_INPUT") or "0.00015")
COST_PER_1K_OUTPUT = float(os.getenv("W7_COST_PER_1K_OUTPUT") or "0.00060")

PROJECTS = ("ALPHA", "BETA", "GAMMA")


def allow_inject() -> bool:
    return (os.getenv("W7_ALLOW_INJECT") or "0").strip() not in ("0", "false", "False")


def users() -> dict[str, dict]:
    """User fixture training. Password lay tu env, khong commit secret that."""
    return {
        "pm-alpha": {
            "password": os.getenv("W7_PM_ALPHA_PASSWORD") or "training-alpha",
            "role": "pm",
            "projects": ["ALPHA"],
        },
        "pm-beta": {
            "password": os.getenv("W7_PM_BETA_PASSWORD") or "training-beta",
            "role": "pm",
            "projects": ["BETA"],
        },
        "pm-gamma": {
            "password": os.getenv("W7_PM_GAMMA_PASSWORD") or "training-gamma",
            "role": "pm",
            "projects": ["GAMMA"],
        },
        "lead": {
            "password": os.getenv("W7_LEAD_PASSWORD") or "training-lead",
            "role": "delivery_lead",
            "projects": ["ALPHA", "BETA", "GAMMA"],
        },
    }
