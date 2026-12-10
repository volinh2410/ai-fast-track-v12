"""Unit test hash/chunk_id + (neu co DB) chay ingest lan 2 skip doc."""

from __future__ import annotations

from ingest import _chunk_id, _sha256


def test_chunk_id_stable_for_same_content():
    h = _sha256("UAT sign-off date: 2026-11-20.")
    a = _chunk_id("REQ-01", h)
    b = _chunk_id("REQ-01", h)
    assert a == b
    assert a.startswith("REQ-01:")
    assert len(a.split(":")[1]) == 16


def test_chunk_id_changes_when_content_changes():
    h1 = _sha256("version A")
    h2 = _sha256("version B")
    assert _chunk_id("REQ-01", h1) != _chunk_id("REQ-01", h2)
