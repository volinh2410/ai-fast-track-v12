"""Tom tat tuy chon. Fact van do Python giu. Loi model thi dung, khong gui."""

from __future__ import annotations

import re

from openai import APIStatusError, APITimeoutError, OpenAI, RateLimitError

from config import OPENAI_API_KEY, OPENAI_BASE_URL, OPENAI_MODEL, PROMPT_FILE
from schemas import ReportBody

_KEY_RE = re.compile(r"\b(?:ALPHA|BETA|GAMMA|REQ|TEC|PM)-\d+\b")


class LLMError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


def _prompt() -> str:
    text = PROMPT_FILE.read_text(encoding="utf-8")
    match = re.search(r"```text\n(.*?)```", text, flags=re.DOTALL)
    if not match:
        raise LLMError("Khong doc duoc prompts.md")
    return match.group(1).strip()


def phrase_narrative(body: ReportBody) -> str:
    if not OPENAI_API_KEY or OPENAI_API_KEY.startswith("replace_"):
        raise LLMError("Thieu OPENAI_API_KEY")
    if not OPENAI_MODEL or OPENAI_MODEL.startswith("choose_"):
        raise LLMError("Thieu OPENAI_MODEL")
    evidence = "\n".join(fact.text for fact in body.progress + body.completed + body.blockers + body.risks)
    client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL, timeout=30.0)
    kwargs = {
        "model": OPENAI_MODEL,
        "messages": [
            {"role": "system", "content": _prompt()},
            {"role": "user", "content": evidence},
        ],
    }
    if not OPENAI_MODEL.startswith("gpt-6"):
        kwargs["temperature"] = 0
    try:
        response = client.chat.completions.create(**kwargs)
    except (APITimeoutError, RateLimitError, APIStatusError) as exc:
        raise LLMError(exc.__class__.__name__) from exc
    text = (response.choices[0].message.content or "").strip()
    if not text:
        raise LLMError("narrative rong")
    allowed = set(body.evidence_issue_keys) | set(body.evidence_doc_ids)
    unknown = [token for token in _KEY_RE.findall(text) if token not in allowed]
    if unknown:
        raise LLMError("narrative them nguon ngoai evidence: " + ",".join(unknown))
    return text
