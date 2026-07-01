"""Persist scan results to CSV or JSON.

Replaces mlb-positive-ev's SQLAlchemy sink with something dependency-free
that works for any opportunity dataclass exposing `as_dict()`.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Sequence


def _rows(results: Sequence[Any]) -> list[dict[str, Any]]:
    return [r.as_dict() if hasattr(r, "as_dict") else dict(r) for r in results]


def save_json(results: Sequence[Any], path: str) -> str:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(_rows(results), indent=2, default=str))
    return path


def save_csv(results: Sequence[Any], path: str) -> str:
    rows = _rows(results)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        Path(path).write_text("")
        return path
    # Flatten any nested values (e.g. arb selections) to strings for CSV.
    flat = [{k: (json.dumps(v, default=str) if isinstance(v, (list, dict)) else v)
             for k, v in row.items()} for row in rows]
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(flat[0].keys()))
        writer.writeheader()
        writer.writerows(flat)
    return path
