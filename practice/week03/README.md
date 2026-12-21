# Week 3 – Semantic document search (pgvector)

Nạp 15 tài liệu giả → chunk → embedding → PostgreSQL/pgvector → `POST /search` top-5 **đã lọc `project_id` trong SQL trước khi xếp hạng**. Chưa gọi model viết câu trả lời (đó là tuần 4).

## File

```text
schema.sql              bảng document_chunks + vector(384)
config.py               paths / DATABASE_URL / chunk size
chunking.py             cắt ~500–800 token, overlap
embeddings.py           OpenAI embedding (nếu có) hoặc MiniLM local
db.py                   psycopg + pgvector
ingest.py               nạp manifest + 15 docs
search.py               filter project → ORDER BY distance → LIMIT k
main.py                 FastAPI POST /search
evaluate_retrieval.py   Recall@5 trên retrieval_gold.json
tests/                  scope / no cross-project leak
output/                 retrieval_eval.json
```

## Database

Postgres local (port 5432) trên máy này **không** phải training DB. Dùng container pgvector:

```powershell
# Docker trong WSL (Windows Docker Desktop chưa có trong PATH)
wsl -e sh -c "docker start aibootcamp-pg || docker run -d --name aibootcamp-pg -e POSTGRES_USER=training -e POSTGRES_PASSWORD=training -e POSTGRES_DB=aibootcamp -p 127.0.0.1:5433:5432 pgvector/pgvector:pg16"
```

Trong `.env` (root kit):

```env
DATABASE_URL=postgresql://training:training@127.0.0.1:5433/aibootcamp
```

(Kit gốc ghi port 5432; ở đây dùng **5433** vì 5432 đã bị PostgreSQL 17 chiếm.)

## Embedding

Máy này dùng Python 3.15 nên **không cài được** `fastembed` / `onnxruntime`. Dùng OpenAI `text-embedding-3-small` với `dimensions=384` để khớp `schema.sql`. Nếu máy có Python 3.11–3.13, có thể để trống `OPENAI_EMBEDDING_MODEL` và dùng local:

`sentence-transformers/all-MiniLM-L6-v2` qua **fastembed** (ONNX, 384-d, khớp `schema.sql`) — tránh cài torch nặng.

```powershell
.\.venv\Scripts\Activate.ps1
pip install "pgvector>=0.3" "fastembed>=0.4,<0.8"
```

## Chạy

```powershell
.\.venv\Scripts\Activate.ps1
python practice/week03/ingest.py
python practice/week03/evaluate_retrieval.py
pytest -q practice/week03/tests
uvicorn main:app --app-dir practice/week03 --reload --port 8003
```

Docs: http://127.0.0.1:8003/docs

Ví dụ:

```powershell
curl -X POST http://127.0.0.1:8003/search `
  -H "Content-Type: application/json" `
  -d "{\"question\":\"What is the UAT sign-off date for Project Alpha?\",\"project_id\":\"ALPHA\",\"top_k\":5}"
```

## Đạt khi

| Check | Mục tiêu |
|---|---|
| Docs indexed | 15/15 |
| Recall@5 | ≥ 80% trên 20 query `retrieval_gold.json` |
| Cross-project | 0 chunk project khác |
| Trade-off | Giải thích được chunk size / top-k / similarity (xem dưới) |

## Trade-offs (mentor hỏi)

- **Chunk size 500–800 token:** fixture hiện ~50–150 token/file → gần như 1 chunk/doc. Chunk lớn giữ đủ context (ngày + owner + risk cùng đoạn); chunk nhỏ hơn sẽ cần nhiều hop hơn khi doc dài.
- **Overlap:** giảm cắt đôi câu quan trọng; với doc ngắn gần như không kích hoạt.
- **top-k = 5:** khớp metric Recall@5; tăng k dễ tăng recall nhưng tuần 4 sẽ nhồi nhiều noise vào prompt.
- **Similarity (cosine):** ranking theo nghĩa; **lọc `project_id` trong `WHERE` trước `ORDER BY … LIMIT`** — không lấy global top-5 rồi mới bỏ project lạ (có thể còn 0 kết quả đúng).

## Gold

`data/evaluation/retrieval_gold.json` — **không sửa**.
