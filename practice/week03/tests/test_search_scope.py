"""Test pham vi search: khong lo cross-project, schema reject cau rong."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

WEEK03 = Path(__file__).resolve().parents[1]
if str(WEEK03) not in sys.path:
    sys.path.insert(0, str(WEEK03))

from search import search  # noqa: E402


def test_search_only_returns_requested_project():
    """Search ALPHA chi duoc tra chunk ALPHA."""
    resp = search(
        "What is the UAT sign-off date for Project Alpha?",
        project_id="ALPHA",
        top_k=5,
    )
    assert resp.hits, "expected some ALPHA hits after ingest"
    assert {h.project_id for h in resp.hits} == {"ALPHA"}


def test_wrong_project_does_not_surface_other_docs():
    """Hoi fact Alpha nhung scope BETA -> khong duoc thay doc Alpha."""
    resp = search(
        "What is the UAT sign-off date for Project Alpha?",
        project_id="BETA",
        top_k=5,
    )
    assert all(h.project_id == "BETA" for h in resp.hits)
    alpha_docs = {"REQ-01", "REQ-04", "TEC-02", "TEC-05", "PM-03"}
    leaked = [h.doc_id for h in resp.hits if h.doc_id in alpha_docs]
    assert leaked == []


def test_empty_question_rejected_by_schema():
    """question rong -> Pydantic bao loi."""
    from schemas import SearchRequest
    with pytest.raises(Exception):
        SearchRequest(question="", project_id="ALPHA")
