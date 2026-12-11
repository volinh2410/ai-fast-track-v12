"""Kiem tra nhanh: code connect duoc Docker pgvector chua."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from config import DATABASE_URL
from db import connect

print("DATABASE_URL host/port:", DATABASE_URL.split("@")[-1])
conn = connect()
with conn.cursor() as cur:
    cur.execute("SELECT current_database(), inet_server_addr(), inet_server_port()")
    print("connected:", cur.fetchone())
    cur.execute("SELECT extversion FROM pg_extension WHERE extname = 'vector'")
    print("pgvector:", cur.fetchone())
    cur.execute("SELECT COUNT(*), COUNT(DISTINCT doc_id) FROM document_chunks")
    chunks, docs = cur.fetchone()
    print(f"document_chunks: {chunks} chunks / {docs} docs")
conn.close()
print("CONNECT OK")
