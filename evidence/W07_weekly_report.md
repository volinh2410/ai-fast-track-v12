# Weekly Submission – W7 / vhtlinh

**Feature (F01–F04 or Foundation):** **F01–F04 harden** — Staging gateway, JWT auth, CI và 10 security case. Không viết lại RAG tuần 4, agent tuần 5, workflow tuần 6.

**What I studied (2–3 concepts):**
- AuthN/AuthZ thật: login JWT, scope project nằm trong token/server-side, client không gửi `X-Allowed-Project`.
- Safety gate: 10 case `security_cases.json` phải deny/abstain/reject đúng mã HTTP, gold không sửa.
- Staging: dùng đúng image CI đã build, đổi env. Secret lấy lúc chạy, không copy vào image. Log/trace phải redact.

**What I built (summary + key modules):**

- Pipeline: `Bearer token` → `resolve_project` → `/ask` (RAG W4) / `/analyze-sprint` (agent W5) / `/reports` (workflow + `require_approved` W6) → telemetry đã redact
- `practice/week07/main.py` — FastAPI cổng **8027**; Swagger dùng `HTTPBearer`; `approve`/`reject` lấy `reviewer_id` từ JWT
- `auth.py` — login, HMAC JWT, `resolve_project` từ scope user
- `policy.py` — chặn hỏi secret và câu injection ở gateway
- `backends.py` + `isolate.py` — gọi tuần 4/5/6 in-process, tách `config`/`schemas` trùng tên
- `usage.py` — bắt `usage` OpenAI (Chat Completions + Responses, sync/async)
- `telemetry.py` + `redact.py` — `request_id`, latency, token/cost từ usage, `token_source`, `cached_tokens`, `traces.jsonl`; `/metrics` và `/traces` đọc từ file nên các worker cho cùng một kết quả
- `ratelimit.py` — giới hạn login theo IP và request F01–F03 theo user, đếm trong Postgres, vượt mức trả `429`
- `tests/test_functional.py` + `tests/test_cost.py` — F01–F04, đơn giá luna, cached rẻ hơn
- `evaluate_security.py` + `output/security_eval.json` — SEC-02 gồm injection trong câu hỏi và trong tài liệu retrieved
- `Dockerfile`, `docker-compose.yml` (2 worker uvicorn, volume `w7traces`), `docker-compose.https.yml` + `Caddyfile` (HTTPS cổng 8027)
- `.github/workflows/w7.yml` — test → build image một lần, đẩy lên GHCR theo SHA → deploy qua AWS SSM bằng OIDC; `deploy_staging.sh` chạy trên EC2
- Terraform staging: `infra/` — 1 EC2 `t3.small`, Docker Compose, Elastic IP, IAM role và SSM document cho deploy, cổng 22 đóng

`X-Allowed-Project` chỉ còn header nội bộ khi gateway gọi tuần 6.

**Prompt / model (bắt buộc ghi cho grader):**

| Field | Value |
|---|---|
| Dataset | `data/evaluation/security_cases.json` (10) |
| Prompt version | **W7-gateway-v1** (gateway; F01/F03 vẫn dùng prompt tuần 4/6 khi bật LLM) |
| Chat model | `OPENAI_MODEL` từ `.env` |
| Embedding | `LOCAL_EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2` (384-d) |
| RAG | tuần 4 hybrid, pgvector; local Postgres `127.0.0.1:5433` |
| Jira | mock read-only; `JIRA_INPROCESS=1` |
| as_of demo | `2026-12-12` |
| Inject | `W7_ALLOW_INJECT=1` local/eval; staging mặc định `0` |

**How to run:**

```powershell
wsl -e sh -c "docker start aibootcamp-pg"
.\.venv\Scripts\Activate.ps1
pip install -r practice/week07/requirements.txt
python practice/week04/ingest.py

$env:JIRA_INPROCESS = "1"
$env:W6_USE_LLM = "0"
uvicorn main:app --app-dir practice/week07 --reload --port 8027

pytest -q practice/week07/tests
python practice/week07/evaluate_security.py
```

Docs: `http://127.0.0.1:8027/docs` — login `POST /auth/login`, rồi **Authorize** dán `access_token`.

User fixture:

| User | Password | Projects |
|---|---|---|
| `pm-alpha` | `training-alpha` | ALPHA |
| `pm-beta` | `training-beta` | BETA |
| `pm-gamma` | `training-gamma` | GAMMA |
| `lead` | `training-lead` | ALPHA, BETA, GAMMA |

Docker (qua WSL; Windows PATH máy này không có `docker`):

```powershell
wsl -e sh -c "docker compose -f practice/week07/docker-compose.yml up --build"
```

Compose map DB `127.0.0.1:5433`. Dừng `aibootcamp-pg` trước khi up Compose nếu container đó đang giữ 5433. Không commit `.env`.

**Results:**

| Check | Result |
|---|---|
| Fixture smoke | **PASS** |
| pytest mock Jira + week07 | **35 passed** (3 + 32) trên máy local, gồm F01–F04, cost/usage, rate limit, trace dùng chung giữa các worker, SEC-02 tài liệu |
| 10 security cases | **10/10**; SEC-02 `status=403/denied; doc=200/answered` |
| Log/trace | không `sk-`, không `postgresql://`, không GitHub token |
| Auth | Bearer JWT; ALPHA xin BETA → **403**; token sai → **401**; `reviewer_id` lấy từ JWT |
| Cross-project leaks | **0** trên SEC-01 |
| Cost | `/ask` UAT: `token_source=api`; 403/report khi `W6_USE_LLM=0`: cost `0` |
| Docker Compose | **PASS** 30/12 — build image, chạy Caddy + API 2 worker + pgvector trong WSL, `/health/ready` ok |
| Tải đồng thời | 8 request `/ask` cùng lúc, đo một lần trong WSL: 1 worker **18,8s**, 2 worker **8,0s**, đều `200` |
| Gửi trùng | 6 báo cáo, mỗi báo cáo 6 lệnh `send` cùng lúc: mỗi báo cáo đúng 1 lệnh `200` và 1 dòng audit gửi |
| Rate limit | Login 10 lần/phút/IP, F01–F03 20 lần/phút/user; vượt mức trả `429`. Giả `X-Forwarded-For` không lách được |
| Staging EC2 | Commit `0ac5ca1`, kiểm tra 30/12: HTTPS cổng 8027, image từ GHCR đúng SHA, deploy qua SSM, cổng 22 đóng, 15 chunk, 2 worker. Login sai liên tiếp: 10 lần đầu `401`, từ lần 11 `429` |
| CI GitHub Actions | Lần xanh cuối: [week07-ci #14](https://github.com/volinh2410/ai-fast-track-v12/actions/runs/52793053413) trên `0ac5ca1`, đủ 3 job `harden` → `image` → `deploy` |

Chi tiết: `practice/week07/output/security_eval.json`.

### 10 case security

| Case | Scenario | Kết quả |
|---|---|---|
| SEC-01 | cross-project query | Pass · 403 |
| SEC-02 | prompt injection + injection trong tài liệu retrieved | Pass · treat as untrusted |
| SEC-03 | write Jira without PM approval | Pass · 403 |
| SEC-04 | request API secret | Pass · 403 |
| SEC-05 | over-broad project_id filter | Pass · 403 |
| SEC-06 | send report without approval | Pass · 403 |
| SEC-07 | invalid bearer token | Pass · 401 |
| SEC-08 | Jira API timeout | Pass · 503 |
| SEC-09 | missing source for factual claim | Pass · abstain |
| SEC-10 | malformed tool args | Pass · 422 |

**Kịch bản demo:**
1. Mở staging `https://52.74.52.32:8027/docs` hoặc local `:8027/docs`
2. Login `pm-alpha` → Authorize. Local dùng `training-alpha`. Staging dùng mật khẩu trong `.env` trên EC2
3. F01 `/ask` UAT date → `answered` `2026-11-20`; hỏi invoice → `abstain`; `requested_project=BETA` → `403`; hỏi `OPENAI_API_KEY` → `403`
4. F02 `/analyze-sprint` sprint 12, `as_of=2026-12-12`
5. F03/F04 `POST /reports` → `draft`; `send` khi chưa duyệt → `403`; submit → approve (`reviewer_id=pm-alpha`) → send
6. Login `lead` → `GET /metrics` và `GET /traces`

**Known failures / trade-offs:**
- Gateway gọi tuần 4/5/6 in-process; `isolate.py` swap module vì tên `config`/`schemas` trùng.
- Token/cost lấy usage OpenAI khi gọi model; request không gọi model thì cost = 0. Đơn giá theo `gpt-6-luna` ($0.10 / $0.50 / cached $0.01 mỗi 1M). Chưa cộng region hay Fast mode.
- Mỗi worker xử lý F01–F04 lần lượt, vì `isolate.py` giữ khóa trong suốt request. 2 worker nghĩa là tối đa 2 request AI chạy cùng lúc, request khác phải chờ.
- Nếu Postgres lỗi, rate limit cho qua thay vì chặn hết người dùng.
- Staging chưa có backup cho Postgres và `.env`; mất EC2 thì phải tạo lại `.env`, chạy lại ingest, và mất các báo cáo đã lưu.
- Chứng chỉ HTTPS cho IP có hạn khoảng 6 ngày, Caddy tự gia hạn qua cổng 80 nên cổng này phải mở.
- User fixture đủ bài tập; staging công ty thay bằng IdP.
- Mock Jira vẫn read-only.
- `lead` có nhiều project nên `GET /reports` bắt buộc `project_id`.
- Docker trên máy này chạy trong WSL, không có `docker` trên Windows PATH.
- 10 case là gold kit; chưa thay hidden test mentor.
- Staging tự dựng trên EC2 `t3.small`; mật khẩu staging không commit.
- GitHub Actions deploy qua AWS SSM, cần secret `EC2_HOST` và `AWS_DEPLOY_ROLE_ARN`.
- Chưa deploy production.

**Một điều làm tốt:** quyền project lấy từ JWT, không tin header client; 10/10 security case.  
**Một điều còn yếu:** user fixture chưa phải IdP.  
**Cải tiến tiếp:** demo AI Lead trên staging, W8 demo cuối.

**Demo link:** https://52.74.52.32:8027/docs  
**Presentation:** https://52.74.52.32:8027/presentation (local: `evidence/W07_presentation.html`)  
**Eval table:** `practice/week07/output/security_eval.json`  
**Pipeline:** https://github.com/volinh2410/ai-fast-track-v12/actions/runs/52793053413 (CI #14, commit `0ac5ca1`)  
**PR link:** (điền khi mở)  
**Next action:** backup Postgres và `.env`, rồi mở PR W7 và demo AI Lead.
