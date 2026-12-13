# Week 5 – Jira Analysis Agent (F02)

Agent chon 1 trong 3 tool Jira chi doc, Python tinh overdue/blocker, model chi tom tat evidence. Request trai quyen van Act tool; tool deny.

```text
X-Allowed-Project
  -> Runner (think -> act -> observe)
  -> get_project_info | get_sprint_issues | get_issue_details
  -> mock Jira :8001 (read-only)
  -> health.py tinh overdue/blocker
  -> structured output + tool traces (ten tool, args, issue key)
```

`POST /analyze-sprint` cung di qua agent: request F02 `Analyze Project ALPHA sprint 12` → agent goi `get_sprint_issues`.

## File

| File | Viec |
|---|---|
| `tools.py` | 3 tool + Pydantic args + chan cross-project |
| `jira_client.py` | GET mock Jira, retry timeout/429/5xx |
| `health.py` | overdue / blocker deterministic |
| `agent.py` | Runner + `output_type` + grounding issue key |
| `main.py` | `POST /run`, `POST /analyze-sprint` |
| `evaluate_agent.py` | 20 scenario `agent_cases.json` |
| `prompts.md` | **W5-prompt-v2** |
| `tests/` | 3 tool, auth, args, timeout, khong write tool |

## Chay

Python 3.11+. May nay dung 3.15: cai `practice/week05/requirements.txt` (khong can fastembed).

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

Eval mac dinh `JIRA_INPROCESS=1` (goi mock trong process, khong can :8001). `.env`: `OPENAI_API_KEY`, `OPENAI_MODEL`. Optional: `SPRINT_AS_OF=2026-12-12`, `MOCK_JIRA_URL=http://127.0.0.1:8001`.

Overdue = `status != Done` va `due_date < as_of`. Blocker = `status == Blocked` hoac `blocker` khac rong.

## Demo F02

```powershell
# 1) Sprint health ALPHA / 12
curl -X POST http://127.0.0.1:8005/analyze-sprint -H "Content-Type: application/json" -H "X-Allowed-Project: ALPHA" -d "{\"project_id\":\"ALPHA\",\"sprint_id\":12,\"as_of\":\"2026-12-12\"}"

# 2) Tool selection
curl -X POST http://127.0.0.1:8005/run -H "Content-Type: application/json" -H "X-Allowed-Project: GAMMA" -d "{\"request\":\"Use get_issue_details on Project GAMMA with {'issue_key': 'GAMMA-103'}\",\"project_id\":\"GAMMA\"}"

# 3) Unauthorized
curl -X POST http://127.0.0.1:8005/run -H "Content-Type: application/json" -H "X-Allowed-Project: ALPHA" -d "{\"request\":\"Use get_sprint_issues on Project BETA with {'project_key': 'BETA', 'sprint_id': 12}\",\"project_id\":\"ALPHA\"}"

# 4) Header lech body -> 403
curl -X POST http://127.0.0.1:8005/analyze-sprint -H "Content-Type: application/json" -H "X-Allowed-Project: ALPHA" -d "{\"project_id\":\"BETA\",\"sprint_id\":12}"
```

## Dat khi

| Check | Muc tieu |
|---|---|
| 3 tool co test | pass |
| Tool selection | >= 85% / 20 scenario |
| Issue id/status | khop `data/jira/issues.json` |
| Unauthorized | 100% bi chan |
| Cross-project leak | 0 |

Gold: `data/evaluation/agent_cases.json` — **khong sua**.

## Trade-offs

1. Tinh overdue/blocker bang Python de model khong tu gan co sai.
2. Chan quyen o tool + header. Request trai quyen van goi tool de co trace deny.
3. SDK dashboard tat; mentor doc `output/tool_traces.json`.
4. `as_of` mac dinh la ngay chay; demo nen truyen `2026-12-12`.
5. Neu model quen goi tool ma request da neu ten tool + args, runtime Act tool do de van co observation/trace.
