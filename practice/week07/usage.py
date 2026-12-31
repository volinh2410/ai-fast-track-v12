"""Bat usage token that tu OpenAI trong mot request gateway."""

from __future__ import annotations

import threading
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Iterator

_STACK: ContextVar[list[dict[str, int]] | None] = ContextVar("w7_usage_stack", default=None)
_LAST: ContextVar[dict[str, int] | None] = ContextVar("w7_usage_last", default=None)
_PATCH_LOCK = threading.Lock()
_PATCH_DEPTH = 0
_ORIGINALS: dict[str, Any] = {}


def _stack() -> list[dict[str, int]]:
    stack = _STACK.get()
    if stack is None:
        stack = []
        _STACK.set(stack)
    return stack


def _empty() -> dict[str, int]:
    return {
        "prompt_tokens": 0,
        "completion_tokens": 0,
        "cached_tokens": 0,
        "calls": 0,
    }


def _as_int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError):
        return 0


def _cached_tokens(usage: Any) -> int:
    details = getattr(usage, "prompt_tokens_details", None) or getattr(
        usage, "input_tokens_details", None
    )
    if details is None and isinstance(usage, dict):
        details = usage.get("prompt_tokens_details") or usage.get("input_tokens_details")
    if details is None:
        return 0
    if isinstance(details, dict):
        return _as_int(details.get("cached_tokens"))
    return _as_int(getattr(details, "cached_tokens", 0))


def add_usage(usage: Any) -> None:
    stack = _stack()
    if not stack or usage is None:
        return
    if isinstance(usage, dict):
        prompt = _as_int(usage.get("prompt_tokens") or usage.get("input_tokens"))
        completion = _as_int(usage.get("completion_tokens") or usage.get("output_tokens"))
    else:
        prompt = _as_int(
            getattr(usage, "prompt_tokens", None) or getattr(usage, "input_tokens", None)
        )
        completion = _as_int(
            getattr(usage, "completion_tokens", None) or getattr(usage, "output_tokens", None)
        )
    bucket = stack[-1]
    bucket["prompt_tokens"] += prompt
    bucket["completion_tokens"] += completion
    bucket["cached_tokens"] += _cached_tokens(usage)
    bucket["calls"] += 1


def snapshot() -> dict[str, int]:
    stack = _stack()
    if not stack:
        return _empty()
    return dict(stack[-1])


def reset_usage() -> None:
    _STACK.set([])
    _LAST.set(_empty())


def last_usage() -> dict[str, int]:
    return dict(_LAST.get() or _empty())


def _record_reply(reply: Any) -> None:
    add_usage(getattr(reply, "usage", None))


def _install_patches() -> None:
    from openai.resources.chat.completions.completions import AsyncCompletions, Completions
    from openai.resources.responses.responses import AsyncResponses, Responses

    if _ORIGINALS:
        return

    _ORIGINALS["completions"] = Completions.create
    _ORIGINALS["async_completions"] = AsyncCompletions.create
    _ORIGINALS["responses"] = Responses.create
    _ORIGINALS["async_responses"] = AsyncResponses.create

    def completions_create(self, *args, **kwargs):
        reply = _ORIGINALS["completions"](self, *args, **kwargs)
        _record_reply(reply)
        return reply

    async def async_completions_create(self, *args, **kwargs):
        reply = await _ORIGINALS["async_completions"](self, *args, **kwargs)
        _record_reply(reply)
        return reply

    def responses_create(self, *args, **kwargs):
        reply = _ORIGINALS["responses"](self, *args, **kwargs)
        _record_reply(reply)
        return reply

    async def async_responses_create(self, *args, **kwargs):
        reply = await _ORIGINALS["async_responses"](self, *args, **kwargs)
        _record_reply(reply)
        return reply

    Completions.create = completions_create  # type: ignore[method-assign]
    AsyncCompletions.create = async_completions_create  # type: ignore[method-assign]
    Responses.create = responses_create  # type: ignore[method-assign]
    AsyncResponses.create = async_responses_create  # type: ignore[method-assign]


def _remove_patches() -> None:
    if not _ORIGINALS:
        return
    from openai.resources.chat.completions.completions import AsyncCompletions, Completions
    from openai.resources.responses.responses import AsyncResponses, Responses

    Completions.create = _ORIGINALS["completions"]  # type: ignore[method-assign]
    AsyncCompletions.create = _ORIGINALS["async_completions"]  # type: ignore[method-assign]
    Responses.create = _ORIGINALS["responses"]  # type: ignore[method-assign]
    AsyncResponses.create = _ORIGINALS["async_responses"]  # type: ignore[method-assign]
    _ORIGINALS.clear()


@contextmanager
def capture_usage() -> Iterator[None]:
    global _PATCH_DEPTH
    _stack().append(_empty())
    with _PATCH_LOCK:
        if _PATCH_DEPTH == 0:
            _install_patches()
        _PATCH_DEPTH += 1
    try:
        yield
    finally:
        with _PATCH_LOCK:
            _PATCH_DEPTH -= 1
            if _PATCH_DEPTH == 0:
                _remove_patches()
        stack = _stack()
        if stack:
            _LAST.set(dict(stack[-1]))
            stack.pop()
