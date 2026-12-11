"""Cau hinh tuan 3: path, .env, chunk size, embedding."""

import os
from pathlib import Path

from dotenv import load_dotenv

WEEK03 = Path(__file__).resolve().parent
ROOT = WEEK03.parent.parent  # practice/week03 -> kit root
DOCS_DIR = ROOT / "data" / "documents"
MANIFEST_PATH = DOCS_DIR / "manifest.json"
GOLD_PATH = ROOT / "data" / "evaluation" / "retrieval_gold.json"
SCHEMA_PATH = WEEK03 / "schema.sql"

load_dotenv(ROOT / ".env")

# Postgres local 17 dang chiem 5432; container pgvector map ra 5433.
DATABASE_URL = (
    os.getenv("DATABASE_URL")
    or "postgresql://training:training@127.0.0.1:5433/aibootcamp"
).strip()

OPENAI_API_KEY = (os.getenv("OPENAI_API_KEY") or "").strip()
OPENAI_BASE_URL = (os.getenv("OPENAI_BASE_URL") or "https://api.openai.com/v1").strip()
# Neu set va goi duoc -> dung OpenAI; khong thi fallback local MiniLM.
OPENAI_EMBEDDING_MODEL = (os.getenv("OPENAI_EMBEDDING_MODEL") or "").strip()
LOCAL_EMBEDDING_MODEL = (
    os.getenv("LOCAL_EMBEDDING_MODEL") or "sentence-transformers/all-MiniLM-L6-v2"
).strip()

# Guide: chunk ~500-800 token, overlap vua phai.
CHUNK_TARGET_TOKENS = int(os.getenv("CHUNK_TARGET_TOKENS") or "650")
CHUNK_OVERLAP_TOKENS = int(os.getenv("CHUNK_OVERLAP_TOKENS") or "80")
TOP_K = 5  # Recall@5
EMBEDDING_DIM = 384  # all-MiniLM-L6-v2 / fastembed
