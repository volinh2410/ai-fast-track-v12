"""Dua practice/week04 vao sys.path khi chay pytest."""

from __future__ import annotations

import sys
from pathlib import Path

WEEK04 = Path(__file__).resolve().parents[1]
if str(WEEK04) not in sys.path:
    sys.path.insert(0, str(WEEK04))
