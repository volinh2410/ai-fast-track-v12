"""Buoc 1: lay tai lieu dung project. Khong tra doc cua project khac."""

from __future__ import annotations

import json
import re

from config import DOCS_MANIFEST, ROOT
from schemas import DocHit

_PROJECT_LINE = re.compile(r"^Project ID:\s*(\w+)\s*$", re.MULTILINE)


class DocsError(Exception):
    def __init__(self, message: str):
        self.message = message
        super().__init__(message)


def _line_starting(text: str, prefix: str) -> str:
    for line in text.splitlines():
        if line.startswith(prefix):
            return line.strip()
    raise DocsError(f"thieu dong '{prefix}'")


def load_project_docs(project_id: str) -> list[DocHit]:
    manifest = json.loads(DOCS_MANIFEST.read_text(encoding="utf-8"))
    hits: list[DocHit] = []
    for row in manifest:
        if row.get("project_id") != project_id:
            continue
        path = ROOT / row["path"]
        text = path.read_text(encoding="utf-8")
        found = _PROJECT_LINE.search(text)
        if found is None or found.group(1).upper() != project_id:
            continue
        uat = _line_starting(text, "UAT sign-off date:")
        release = _line_starting(text, "Planned release:")
        risk = _line_starting(text, "The main delivery risk is")
        passage = "\n".join([uat, release, risk])
        hits.append(
            DocHit(
                doc_id=row["doc_id"],
                project_id=project_id,
                title=row["title"],
                category=row["category"],
                passage=passage,
                uat_line=uat,
                release_line=release,
                risk_line=risk,
            )
        )
    if not hits:
        raise DocsError(f"khong co tai lieu cho {project_id}")
    return hits
