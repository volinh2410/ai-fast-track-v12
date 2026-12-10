"""Cau hinh tuan 4: RAG classic + hybrid (Azure/DL.AI techniques)."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

WEEK04 = Path(__file__).resolve().parent
ROOT = WEEK04.parent.parent
WEEK03 = WEEK04.parent / "week03"
GOLD_PATH = ROOT / "data" / "evaluation" / "rag_gold.json"
PROMPT_FILE = WEEK04 / "prompts.md"
OUTPUT_DIR = WEEK04 / "output"

load_dotenv(ROOT / ".env")

OPENAI_API_KEY = (os.getenv("OPENAI_API_KEY") or "").strip()
OPENAI_MODEL = (os.getenv("OPENAI_MODEL") or "").strip()
OPENAI_BASE_URL = (os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").strip()

TOP_K = int(os.getenv("RAG_TOP_K") or "5")
# Lay nhieu ung vien hon top_k de fusion / rerank (Azure: candidate set -> rank).
CANDIDATE_K = int(os.getenv("RAG_CANDIDATE_K") or "10")
MIN_SCORE = float(os.getenv("RAG_MIN_SCORE") or "0.20")
LLM_TIMEOUT = float(os.getenv("RAG_LLM_TIMEOUT") or "45")

# Hybrid = vector (semantic) + keyword (BM25) + RRF (DeepLearning.AI / Azure classic RAG).
RAG_HYBRID = (os.getenv("RAG_HYBRID") or "1").strip() not in ("0", "false", "False")
RRF_K = int(os.getenv("RAG_RRF_K") or "60")
RAG_QUERY_REWRITE = (os.getenv("RAG_QUERY_REWRITE") or "1").strip() not in (
    "0",
    "false",
    "False",
)

PROMPT_VERSION = (os.getenv("RAG_PROMPT_VERSION") or "W4-prompt-v3").strip()

PROJECTS = ("ALPHA", "BETA", "GAMMA")
