# Weekly Submission – W4 / vhtlinh

**Feature (F01–F04 or Foundation):** **F01** — Knowledge Assistant có citation (Gate 2).

**What I studied (2–3 concepts):**
- Classic RAG (Azure): retrieve → prompt grounding → generate; hybrid keyword+vector; security at query time.
- DL.AI: BM25, semantic search, **RRF hybrid**, query rewrite, rerank, eval/observability.
- Fluent ≠ correct: citation exact substring; abstain/deny/conflict trong **code**.

**What I built (summary + key modules):**

- Pipeline: `query_rewrite` → vector + BM25 → `RRF` → lexical `rerank` → grounded LLM
- `retrieval.py` / `keyword_search.py` / `rrf.py` / `rerank.py` / `query_rewrite.py`
- `rag.py` — deny; exact-cite; conflict; `meta.retrieval` trace
- `ingest.py` — `chunk_id`/hash incremental
- `prompts.md` (**W4-prompt-v3**); `main.py` + `X-Allowed-Project`
- `evaluate_rag.py` + tests (security + hybrid/RRF)

**Prompt / model (bắt buộc ghi cho grader):**

| Field | Value |
|---|---|
| Dataset | `data/evaluation/rag_gold.json` (30) |
| Prompt | **W4-prompt-v3** |
| Chat model | từ `.env` `OPENAI_MODEL` |
| Embedding | week03 local MiniLM / fastembed (384-d) |
| Retrieval | hybrid RRF (`RAG_HYBRID=1`), `top_k=5`, `candidate_k=10` |

**How to run:**

```powershell
wsl -e sh -c "docker start aibootcamp-pg"
.\.venv\Scripts\Activate.ps1
python practice/week03/ingest.py
uvicorn main:app --app-dir practice/week04 --reload --port 8004
python practice/week04/evaluate_rag.py
python practice/week04/export_citation_review.py
pytest -q practice/week04/tests
```

**Results:**

| Check | Result |
|---|---|
| Answerable đúng | xem `output/rag_eval.json` (≥ 85%) |
| Citation exact-backed | xem eval (≥ 90%) |
| Unanswerable abstain | 100% required |
| Unauthorized deny | 100% required |
| Cross-project leaks | **0** |
| pytest | security + reliability cases |
| Secrets in git/log | none (`.env` only) |

**Security cases covered in tests:**
1. Cross-project question → `denied`, no LLM  
2. `X-Allowed-Project` ≠ body → **403**  
3. Fake / paraphrased citation → stripped; answered→abstain  
4. Doc jailbreak line scrubbed before prompt  
5. Upstream 429/502/504 mapped, không sập API  

**Known failures / trade-offs:**
- Nhiều doc cùng project lặp fact → `expected_source_hit` có thể < 100% dù citation vẫn evidence-backed (báo cáo tách metric này).
- Exact-substring siết hơn → an toàn hơn với grader nghiêm, nhưng nhạy với model paraphrase.
- Conflict path sẵn sàng; public gold gần như không conflict trong cùng project.

**Một điều làm tốt:** citation gate ở application code (không tin model).  
**Một điều còn yếu:** chưa có ANN index / hybrid BM25 (corpus 15 docs chưa cần).  
**Cải tiến tiếp:** tuần 5 gắn Jira tools; cân nhắc structured outputs json_schema khi model hỗ trợ ổn.

**Demo link:** local `:8004/docs`  
**Presentation:** `evidence/W04_presentation.html` (mở bằng browser; ←/→ chuyển slide)  
**Eval table:** `practice/week04/output/rag_eval.json`  
**PR link:** (điền khi mở)  
**Next action:** W5 Jira Analysis Agent (F02).
