# Weekly Submission – W3 / vhtlinh

**Feature (F01–F04 or Foundation):** Foundation cho **F01** — semantic search trên pgvector (chưa sinh câu trả lời; đó là W4).

**What I studied (2–3 concepts):**
- Chunking + metadata (`doc_id`, `project_id`, offsets) trước khi embed.
- Vector similarity (cosine) + **filter `project_id` trong SQL trước top-k** (không post-filter).
- Recall@5: gold doc có trong top-5 chunk (theo `doc_id`) trên 20 query.

**What I built (summary + key modules):**

- `practice/week03/schema.sql` — `document_chunks` + `vector(384)`
- `practice/week03/chunking.py` — ~500–800 token, overlap
- `practice/week03/embeddings.py` — OpenAI embedding nếu có; fallback **fastembed** MiniLM
- `practice/week03/ingest.py` — nạp 15 docs từ `manifest.json`
- `practice/week03/search.py` + `main.py` — `POST /search` top-5
- `practice/week03/evaluate_retrieval.py` — chấm Recall@5
- `practice/week03/tests/` — không lộ cross-project

**Mô hình hệ thống (architecture):**

```text
① INGEST
  15 docs + manifest → chunking (~650 tok, overlap 80)
    → embedding (MiniLM 384-d) → Postgres/pgvector (document_chunks)

② SEARCH  (semantic, exact k-NN trong scope)
  question + project_id → embed query (cùng model)
    → SQL: WHERE project_id = ?  ORDER BY embedding <=> query  LIMIT k
    → top-k hits + score  (score = 1 − cosine_distance)
```

- Similarity: toán tử pgvector `<=>` (cosine distance); rank trong SQL, không so keyword.
- Index: B-tree trên `project_id`. **Chưa** dùng ANN (HNSW/IVFFlat) — corpus 15 vector → exact scan.
- Scope: filter project **trước** top-k (không post-filter).
- Không threshold score: câu lạc đề vẫn có thể đủ `top_k` hit trong project (refuse → W4).
- Stack: FastAPI `:8003` · Docker pgvector `:5433` · modules trong `practice/week03`.

**Mô hình embedding:**

| | Đang dùng | Optional (khi có quyền) |
|---|---|---|
| Model | `all-MiniLM-L6-v2` | `text-embedding-3-small` |
| Runtime | fastembed (ONNX, local) | OpenAI Embeddings API |
| Dim | **384** → `vector(384)` | 1536 → phải đổi schema + re-ingest |
| Phí | $0 | theo token OpenAI |
| Cấu hình | `LOCAL_EMBEDDING_MODEL` | `OPENAI_EMBEDDING_MODEL` |

`embeddings.get_embedder()` thử OpenAI trước; 403/lỗi → fallback local. Chat `gpt-6-luna` **không** phải embedding model. Ingest và search **bắt buộc cùng** embedding space.

**How to run:**

```powershell
# pgvector (WSL docker; port 5433 vì 5432 = Postgres 17 local)
wsl -e sh -c "docker start aibootcamp-pg || docker run -d --name aibootcamp-pg --restart unless-stopped -e POSTGRES_USER=training -e POSTGRES_PASSWORD=training -e POSTGRES_DB=aibootcamp -p 127.0.0.1:5433:5432 pgvector/pgvector:pg16"

.\.venv\Scripts\Activate.ps1
pip install "pgvector>=0.3" "fastembed>=0.4,<0.8"
# .env: DATABASE_URL=...@127.0.0.1:5433/aibootcamp

python practice/week03/ingest.py
python practice/week03/evaluate_retrieval.py
pytest -q practice/week03/tests
uvicorn main:app --app-dir practice/week03 --reload --port 8003
```

**Results:**

| Check | Result |
|---|---|
| Docs indexed | **15/15** |
| Recall@5 | **20/20 = 100%** (≥ 80%) |
| Cross-project leaks | **0** |
| pytest scope | **3 passed** |
| Embedding | local `all-MiniLM-L6-v2` via fastembed (OpenAI project không có embedding model) |

Chi tiết case: `practice/week03/output/retrieval_eval.json`.

**Known failures / trade-offs:**
- Docs fixture rất ngắn → thực tế 1 chunk/doc; chunk 500–800 vẫn đúng contract bài.
- OpenAI key hiện chỉ chat Luna → không dùng `text-embedding-*`; local ONNX đủ cho gate public gold.
- Port DB: kit mặc định 5432; máy này dùng **5433**.
- Container Docker trong WSL cần `docker start aibootcamp-pg` nếu bị stop.

**Demo link:** Chưa có.

**PR link:** Chưa mở. Code local trong `practice/week03`.

**Next action:** Tuần 4 — nối retrieval với LLM (citation, refuse khi thiếu evidence, 0 cross-project).
