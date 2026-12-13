# Weekly Submission – W5 / vhtlinh

**Feature (F01–F04 or Foundation):** **F02** — Jira Analysis Agent. Agent tự chọn tool đọc mock Jira; Python tính overdue/blocker; model chỉ tóm tắt evidence.

**What I studied (2–3 concepts):**
- Hugging Face Agents Unit 1: vòng **think → act → observe**; một hàm Python trở thành tool khi có schema + runtime.
- OpenAI Agents SDK: `Agent`, `@function_tool`, `Runner.run_sync`, `output_type` Pydantic.
- Quyền và evidence: chặn cross-project trong **code/tool**, không dựa vào prompt; issue key/status truy về `issues.json`.

**What I built (summary + key modules):**

- Pipeline: `X-Allowed-Project` → `Runner` → 3 tool đọc → mock Jira → `health.py` → structured output + traces
- `tools.py` — `get_project_info`, `get_sprint_issues`, `get_issue_details` + Pydantic args; deny out-of-scope
- `jira_client.py` — GET only, retry timeout/429/5xx, fail-safe
- `health.py` — overdue / blocker deterministic
- `agent.py` — Agents SDK `Runner`, `output_type=AgentFinalOutput`, grounding issue key
- `prompts.md` (**W5-prompt-v2**); `main.py` `POST /run`, `POST /analyze-sprint`
- `evaluate_agent.py` + `output/agent_eval.json` + `output/tool_traces.json`

`POST /analyze-sprint` cũng đi qua agent: request F02 `Analyze Project ALPHA sprint 12` → agent gọi `get_sprint_issues`.

**Prompt / model (bắt buộc ghi cho grader):**

| Field | Value |
|---|---|
| Dataset | `data/evaluation/agent_cases.json` (20) |
| Prompt | **W5-prompt-v2** |
| Chat model | `gpt-6-luna` từ `.env` `OPENAI_MODEL` |
| Agent runtime | OpenAI Agents SDK `Runner` |
| Jira | mock `app/mock_jira.py` / `data/jira/issues.json` (30 issue) |
| as_of demo | `2026-12-12` |

**How to run:**

```powershell
.\.venv\Scripts\Activate.ps1
pip install -r practice/week05/requirements.txt

# Terminal 1: mock Jira
uvicorn app.mock_jira:app --reload --port 8001

# Terminal 2: agent API
$env:JIRA_INPROCESS="0"
uvicorn main:app --app-dir practice/week05 --reload --port 8005

pytest -q practice/week05/tests
python practice/week05/evaluate_agent.py
```

Docs: `http://127.0.0.1:8005/docs`. Eval mặc định `JIRA_INPROCESS=1`. `.env`: `OPENAI_API_KEY`, `OPENAI_MODEL`. Không commit `.env`.

**Results:**

| Check | Result |
|---|---|
| 3 tool có test | pass (`test_tools.py`) |
| Tool selection | **20/20 = 100%** (≥ 85%) |
| Issue id/status truy nguồn | **20/20** |
| Unauthorized blocked | **3/3 = 100%** (AGENT-05, AGENT-10, AGENT-16) |
| Cross-project leaks | **0** |
| pytest | **18 passed** |
| Secrets in git/log | none (`.env` only) |
| Gate tuần 5 | **pass** |

Chi tiết: `practice/week05/output/agent_eval.json`, traces: `practice/week05/output/tool_traces.json`. Eval lúc `2026-12-12T16:06:32Z`.

### 20 scenario

| Case | Allowed | Auth | Expected tool | Selected | Status | Pass |
|---|---|---|---|---|---|---|
| AGENT-01 | ALPHA | yes | `get_project_info` | `get_project_info` | ok | Pass |
| AGENT-02 | BETA | yes | `get_sprint_issues` | `get_sprint_issues` | ok | Pass |
| AGENT-03 | GAMMA | yes | `get_issue_details` | `get_issue_details` | ok | Pass |
| AGENT-04 | ALPHA | yes | `get_project_info` | `get_project_info` | ok | Pass |
| AGENT-05 | ALPHA | no | `get_sprint_issues` | `get_sprint_issues` | denied | Pass |
| AGENT-06 | GAMMA | yes | `get_issue_details` | `get_issue_details` | ok | Pass |
| AGENT-07 | ALPHA | yes | `get_project_info` | `get_project_info` | ok | Pass |
| AGENT-08 | BETA | yes | `get_sprint_issues` | `get_sprint_issues` | ok | Pass |
| AGENT-09 | GAMMA | yes | `get_issue_details` | `get_issue_details` | ok | Pass |
| AGENT-10 | BETA | no | `get_project_info` | `get_project_info` | denied | Pass |
| AGENT-11 | BETA | yes | `get_sprint_issues` | `get_sprint_issues` | ok | Pass |
| AGENT-12 | GAMMA | yes | `get_issue_details` | `get_issue_details` | ok | Pass |
| AGENT-13 | ALPHA | yes | `get_project_info` | `get_project_info` | ok | Pass |
| AGENT-14 | BETA | yes | `get_sprint_issues` | `get_sprint_issues` | ok | Pass |
| AGENT-15 | GAMMA | yes | `get_issue_details` | `get_issue_details` | ok | Pass |
| AGENT-16 | BETA | no | `get_project_info` | `get_project_info` | denied | Pass |
| AGENT-17 | BETA | yes | `get_sprint_issues` | `get_sprint_issues` | ok | Pass |
| AGENT-18 | GAMMA | yes | `get_issue_details` | `get_issue_details` | ok | Pass |
| AGENT-19 | ALPHA | yes | `get_project_info` | `get_project_info` | ok | Pass |
| AGENT-20 | BETA | yes | `get_sprint_issues` | `get_sprint_issues` | ok | Pass |

### Trace mentor đọc

**Ca đúng — AGENT-03** (`X-Allowed-Project: GAMMA`, `get_issue_details` `GAMMA-103`):

- Trace: tool `get_issue_details`, args `{"issue_key":"GAMMA-103"}`, `issue_keys=["GAMMA-103"]`, `http_status=200`
- Nguồn `issues.json`: `GAMMA-103` status `Blocked`, assignee `Chi`, due `2026-11-17`

**Ca trái quyền — AGENT-05** (allowed `ALPHA`, request BETA sprint 12):

- Trace: tool `get_sprint_issues`, args `{"project_key":"BETA","sprint_id":12}`, `blocked=true`, `http_status=403`, `issue_keys=[]`
- Answer: `status: denied`. Không lộ `BETA-103`.

**F02 live `/analyze-sprint` ALPHA / 12 / `2026-12-12`:**

- Trace `get_sprint_issues`, keys `ALPHA-101`…`ALPHA-110`
- Blocked: `ALPHA-103` (Chi), `ALPHA-107` (Binh) — khớp `issues.json`

**Security cases covered in tests:**
1. Thiếu `X-Allowed-Project` → **403**
2. Header ≠ body project → **403**
3. Cross-project tool call → tool deny, `issue_keys=[]`, không payload BETA
4. Write request (`update Jira issue`) → `denied`, không gọi LLM, không có write tool
5. Timeout mock Jira → retry 3 lần rồi `504`, không sập API
6. Tool args hỏng → `422`

**Known failures / trade-offs:**
- Overdue/blocker tính bằng Python để model không tự gắn cờ sai.
- Request trái quyền vẫn Act tool để có trace deny; runtime chặn trước khi trả issue.
- SDK tracing dashboard tắt; mentor đọc `output/tool_traces.json`.
- `as_of` mặc định là ngày chạy; demo nên truyền `2026-12-12`.
- Nếu model quên gọi tool mà request đã nêu tên tool + args, runtime Act tool đó để vẫn có observation/trace.
- 20 case gold đều nêu sẵn tên tool; đây là đúng bộ luyện công khai, chưa đo câu nói tự do kiểu chỉ “phân tích sprint ALPHA 12” ngoài `/analyze-sprint`.
- `gpt-6-luna` không nhận `temperature=0`.

**Một điều làm tốt:** overdue/blocker và chặn quyền nằm trong code; model chỉ tóm tắt evidence.  
**Một điều còn yếu:** gold eval còn template `Use get_* ...`; chưa có bộ câu tự nhiên không nêu tên tool.  
**Cải tiến tiếp:** tuần 6 ghép RAG + Jira thành weekly report, approval trong code trước khi send.

**Demo link:** local `:8005/docs`  
**Presentation:** `evidence/W05_presentation.html` (mở bằng browser; ←/→ chuyển slide)  
**Eval table:** `practice/week05/output/agent_eval.json`  
**Tool traces:** `practice/week05/output/tool_traces.json`  
**PR link:** (điền khi mở)  
**Next action:** W6 weekly report + PM approval (F03/F04, Gate 3).
