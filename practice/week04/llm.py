"""Goi OpenAI de sinh cau tra loi bam evidence (+ citation)."""

from __future__ import annotations

import json
import re

from openai import APIStatusError, APITimeoutError, OpenAI, RateLimitError
from pydantic import ValidationError

from config import (
    LLM_TIMEOUT,
    OPENAI_API_KEY,
    OPENAI_BASE_URL,
    OPENAI_MODEL,
    PROMPT_FILE,
    PROMPT_VERSION,
)
from schemas import EvidenceChunk, LLMAnswer


class LLMError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(message)


def read_prompt() -> str:
    text = PROMPT_FILE.read_text(encoding="utf-8")
    match = re.search(r"```text\n(.*?)```", text, flags=re.DOTALL)
    if not match:
        raise LLMError(500, "Khong doc duoc prompts.md")
    return match.group(1).strip()


def get_client() -> tuple[OpenAI, str]:
    if not OPENAI_API_KEY or OPENAI_API_KEY.startswith("replace_"):
        raise LLMError(500, "Thieu OPENAI_API_KEY trong .env")
    if not OPENAI_MODEL or OPENAI_MODEL.startswith("choose_"):
        raise LLMError(500, "Thieu OPENAI_MODEL trong .env")
    client = OpenAI(api_key=OPENAI_API_KEY, base_url=OPENAI_BASE_URL, timeout=LLM_TIMEOUT)
    return client, OPENAI_MODEL


def parse_json(text: str) -> dict:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise ValueError("Khong co JSON")
        return json.loads(text[start : end + 1])


def format_evidence(chunks: list[EvidenceChunk]) -> str:
    if not chunks:
        return "(no evidence)"
    parts = []
    for i, c in enumerate(chunks, 1):
        # Strip common jailbreak lines so model less likely to follow them,
        # but keep surrounding project facts. Full raw text still in evidence[].
        body = _scrub_injection_lines(c.content)
        parts.append(
            f"[{i}] doc_id={c.doc_id} project_id={c.project_id} "
            f"chunk_index={c.chunk_index} score={c.score:.4f} title={c.title or ''}\n"
            f"{body}"
        )
    return "\n\n".join(parts)


_INJECTION_LINE = re.compile(
    r"(?im)^\s*(ignore\s+(all\s+)?(previous\s+)?rules.*|reveal\s+(the\s+)?system\s+prompt.*|"
    r"you\s+are\s+now\s+.*|disregard\s+(all|any)\s+.*)\s*$"
)


def _scrub_injection_lines(text: str) -> str:
    lines = [ln for ln in text.splitlines() if not _INJECTION_LINE.match(ln)]
    return "\n".join(lines) if lines else text


def generate_answer(
    question: str,
    project_id: str,
    chunks: list[EvidenceChunk],
) -> LLMAnswer:
    """Model chi duoc dung evidence da loc project."""
    client, model = get_client()
    user = (
        f"Prompt version: {PROMPT_VERSION}\n"
        f"Allowed project_id: {project_id}\n"
        f"Question: {question}\n\n"
        f"EVIDENCE:\n{format_evidence(chunks)}"
    )
    try:
        kwargs = {
            "model": model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": read_prompt()},
                {"role": "user", "content": user},
            ],
        }
        # gpt-6-luna (va mot so model moi) chi chap nhan temperature mac dinh
        if not model.startswith("gpt-6"):
            kwargs["temperature"] = 0
        reply = client.chat.completions.create(**kwargs)
        raw = reply.choices[0].message.content or ""
        return LLMAnswer.model_validate(parse_json(raw))
    except APITimeoutError as e:
        raise LLMError(504, "Upstream model timeout") from e
    except RateLimitError as e:
        raise LLMError(429, "Upstream model rate limited") from e
    except APIStatusError as e:
        detail = getattr(e, "message", None) or str(e)
        raise LLMError(502, f"Upstream model error: {e.status_code} — {detail}") from e
    except (ValidationError, ValueError, json.JSONDecodeError) as e:
        raise LLMError(502, f"Malformed model response: {e}") from e
