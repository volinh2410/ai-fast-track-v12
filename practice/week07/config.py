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

# Container dat W7_TRACES_DIR vao volume de traces con lai sau khi deploy.
TRACES_DIR = Path((os.getenv("W7_TRACES_DIR") or "").strip() or OUTPUT_DIR)

OPENAI_API_KEY = (os.getenv("OPENAI_API_KEY") or "").strip()
OPENAI_MODEL = (os.getenv("OPENAI_MODEL") or "").strip()
DATABASE_URL = (
    os.getenv("DATABASE_URL")
    or "postgresql://training:training@127.0.0.1:5433/aibootcamp"
).strip()

DEFAULT_JWT_SECRET = "training-week07-local-only"
JWT_SECRET = (os.getenv("W7_JWT_SECRET") or DEFAULT_JWT_SECRET).strip()
JWT_TTL_SECONDS = int(os.getenv("W7_JWT_TTL_SECONDS") or str(8 * 3600))
PROMPT_VERSION = (os.getenv("W7_PROMPT_VERSION") or "W7-gateway-v1").strip()
PASSWORD_ENVS = (
    "W7_PM_ALPHA_PASSWORD",
    "W7_PM_BETA_PASSWORD",
    "W7_PM_GAMMA_PASSWORD",
    "W7_LEAD_PASSWORD",
)

# Gia USD / 1K token. Mac dinh theo model; env ghi de khi can.
_MODEL_RATES_PER_1K = {
    "gpt-6-luna": (0.00010, 0.00050, 0.00001),
    "gpt-4o-mini": (0.00015, 0.00060, 0.000075),
}


def cost_rates(model: str | None = None) -> tuple[float, float, float]:
    """Tra (input, output, cached_input) theo 1K token."""
    env_in = (os.getenv("W7_COST_PER_1K_INPUT") or "").strip()
    env_out = (os.getenv("W7_COST_PER_1K_OUTPUT") or "").strip()
    env_cached = (os.getenv("W7_COST_PER_1K_CACHED") or "").strip()
    name = (model or OPENAI_MODEL or "").strip().lower()
    default_in, default_out, default_cached = _MODEL_RATES_PER_1K.get(
        name, (0.00010, 0.00050, 0.00001)
    )
    for prefix, rates in _MODEL_RATES_PER_1K.items():
        if name.startswith(prefix):
            default_in, default_out, default_cached = rates
            break
    return (
        float(env_in) if env_in else default_in,
        float(env_out) if env_out else default_out,
        float(env_cached) if env_cached else default_cached,
    )


COST_PER_1K_INPUT, COST_PER_1K_OUTPUT, COST_PER_1K_CACHED = cost_rates()

PROJECTS = ("ALPHA", "BETA", "GAMMA")


def _flag(name: str, default: str = "0") -> bool:
    return (os.getenv(name) or default).strip() not in ("0", "false", "False")


# So request moi phut: login tinh theo IP, API goi AI tinh theo user. 0 = tat.
_RATE_LIMITS = {"login": ("W7_RATE_LOGIN_PER_MIN", 10), "ai": ("W7_RATE_AI_PER_MIN", 20)}


def rate_limit(kind: str) -> int:
    name, default = _RATE_LIMITS[kind]
    raw = (os.getenv(name) or "").strip()
    return int(raw) if raw else default


def allow_inject() -> bool:
    return _flag("W7_ALLOW_INJECT")


def allow_probe() -> bool:
    raw = os.getenv("W7_ENABLE_PROBE")
    if raw is not None and raw.strip() != "":
        return raw.strip() not in ("0", "false", "False")
    return runtime_env() not in {"staging", "production"}


def cors_origins() -> list[str]:
    raw = (os.getenv("W7_CORS_ORIGINS") or "http://127.0.0.1:8027,http://localhost:8027").strip()
    return [item.strip() for item in raw.split(",") if item.strip()]


def runtime_env() -> str:
    return (os.getenv("W7_ENV") or "local").strip().lower()


def assert_runtime_secrets() -> None:
    """Staging/production khong duoc chay bang secret mac dinh trong source."""
    if runtime_env() not in {"staging", "production"}:
        return
    secret = (os.getenv("W7_JWT_SECRET") or "").strip()
    if not secret or secret == DEFAULT_JWT_SECRET:
        raise RuntimeError("W7_JWT_SECRET must be set for staging")
    missing = [name for name in PASSWORD_ENVS if not (os.getenv(name) or "").strip()]
    if missing:
        raise RuntimeError("staging passwords must come from env: " + ", ".join(missing))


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
