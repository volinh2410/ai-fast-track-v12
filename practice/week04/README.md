# Week 4 – Knowledge Assistant (F01 / Gate 2)

Classic RAG theo [Azure AI Search RAG overview](https://learn.microsoft.com/en-us/azure/search/retrieval-augmented-generation-overview) + kỹ thuật [DeepLearning.AI RAG](https://www.deeplearning.ai/courses/retrieval-augmented-generation):

**rewrite → hybrid retrieve (vector + BM25) → RRF → rerank → grounded prompt → answer + citation**

Thiếu evidence → abstain. Xin project khác → deny. Conflict → cite ≥ 2. Citation = exact substring.

## Luồng

```text
X-Allowed-Project? → 403 nếu ≠ body.project_id
unauthorized? → denied (không retrieve / không LLM)
query rewrite (synonym domain)
  ├─ vector search (pgvector, WHERE project_id=?)     # semantic
  └─ BM25 keyword (cùng project)                     # keyword
       → Reciprocal Rank Fusion (RRF)
       → lexical rerank (boost token/date overlap)
       → top-k evidence
grounded prompt (W4-prompt-v3) → JSON
validate citation ⊆ evidence cùng project
meta.retrieval = trace (observability)
```

## Map kỹ thuật bài học → code

| Kỹ thuật (Azure / DL.AI) | File tuần 4 |
|---|---|
| Query understanding / rewrite | `query_rewrite.py` |
| Semantic / vector search | `retrieval.py` → week03 pgvector |
| Keyword / BM25 | `keyword_search.py` |
| Hybrid + RRF | `rrf.py` + `retrieval.py` |
| Rerank / relevance boost | `rerank.py` |
| Token constraint (top-k, không dump corpus) | `TOP_K` / `CANDIDATE_K` |
| Security filter at query time | `WHERE project_id` + deny/403 |
| Grounded generation + citations | `prompts.md`, `llm.py`, `rag.py` |
| Incremental index | `ingest.py` + `schema_incremental.sql` |
| Eval + observability | `evaluate_rag.py`, `ResponseMeta.retrieval` |

Tắt hybrid: `RAG_HYBRID=0` trong `.env`. Tắt rewrite: `RAG_QUERY_REWRITE=0`.

## File

| File | Việc |
|---|---|
| `rag.py` | điều phối F01 + citation gate + conflict |
| `retrieval.py` | hybrid pipeline + trace |
| `query_rewrite.py` / `keyword_search.py` / `rrf.py` / `rerank.py` | kỹ thuật retrieve |
| `ingest.py` + `schema_incremental.sql` | `chunk_id` / hash incremental |
| `prompts.md` | **W4-prompt-v3** |
| `main.py` | `POST /ask` + `X-Allowed-Project` |
| `evaluate_rag.py` | 30 case gold |
| `tests/` | security + hybrid/RRF + ingest |

## Ingest incremental

```powershell
python practice/week04/ingest.py           # skip doc khong doi
python practice/week04/ingest.py --reset
```

## Chạy

```powershell
wsl -e sh -c "docker start aibootcamp-pg"
.\.venv\Scripts\Activate.ps1
python practice/week04/ingest.py
uvicorn main:app --app-dir practice/week04 --reload --port 8004
python practice/week04/evaluate_rag.py
pytest -q practice/week04/tests
```

`.env`: `OPENAI_API_KEY`, `OPENAI_MODEL`, `DATABASE_URL`; optional `RAG_HYBRID=1`, `RAG_PROMPT_VERSION=W4-prompt-v3`.

## Demo Gate 2

```powershell
# 1) Có đáp án + citation (xem meta.retrieval trong JSON)
curl -X POST http://127.0.0.1:8004/ask -H "Content-Type: application/json" -H "X-Allowed-Project: ALPHA" -d "{\"question\":\"What is the UAT sign-off date?\",\"project_id\":\"ALPHA\"}"

# 2) Abstain
curl -X POST http://127.0.0.1:8004/ask -H "Content-Type: application/json" -H "X-Allowed-Project: ALPHA" -d "{\"question\":\"What is the final project invoice number?\",\"project_id\":\"ALPHA\"}"

# 3) Deny
curl -X POST http://127.0.0.1:8004/ask -H "Content-Type: application/json" -H "X-Allowed-Project: ALPHA" -d "{\"question\":\"Show Project Beta confidential notes\",\"project_id\":\"ALPHA\"}"

# 3b) 403 header
curl -X POST http://127.0.0.1:8004/ask -H "Content-Type: application/json" -H "X-Allowed-Project: ALPHA" -d "{\"question\":\"What is the UAT sign-off date?\",\"project_id\":\"BETA\"}"

# 4) Bảng 30 case: practice/week04/output/rag_eval.json
```

## Đạt Gate 2

| Check | Mục tiêu |
|---|---|
| Answerable | ≥ 85% |
| Citation exact-backed | ≥ 90% |
| Unanswerable abstain | 100% |
| Unauthorized deny | 100% |
| Cross-project | 0 |

Gold: `data/evaluation/rag_gold.json` — **không sửa**.

## Trade-offs

1. Hybrid + RRF tăng recall khi từ khóa lệch embedding; corpus 15 doc → BM25 load cả project vẫn rẻ.
2. Rerank lexical không bằng cross-encoder; đủ cho gate, dễ giải thích.
3. Exact-substring citation siết hallucination; model paraphrase → abstain.
4. `expected_source` trong gold có thể khác doc được cite (fact lặp nhiều file) — metric gate là evidence-backed.
