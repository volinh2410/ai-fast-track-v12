"""Dua practice/week05 vao sys.path; mock Jira chay in-process."""

from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ["JIRA_INPROCESS"] = "1"

WEEK05 = Path(__file__).resolve().parents[1]
ROOT = WEEK05.parent.parent
if str(WEEK05) not in sys.path:
    sys.path.insert(0, str(WEEK05))
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
