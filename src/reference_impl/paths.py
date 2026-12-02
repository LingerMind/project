from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results" / "provisional"
TABLES = RESULTS / "tables"
FIGS = RESULTS / "figures"
LOGS = RESULTS / "logs"


def ensure_dirs() -> None:
    for d in (TABLES, FIGS, LOGS):
        d.mkdir(parents=True, exist_ok=True)
