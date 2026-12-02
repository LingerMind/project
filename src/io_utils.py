"""Reproducibility helpers: seeds, directories, CSV/JSON writers, run log."""

from __future__ import annotations

import csv
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
TABLES = RESULTS / "tables"
FIGS = RESULTS / "figures"
LOGS = RESULTS / "logs"


def ensure_dirs() -> None:
    for d in (TABLES, FIGS, LOGS):
        d.mkdir(parents=True, exist_ok=True)


def set_seed(seed: int) -> np.random.Generator:
    """One seed -> one generator. Never use the global np.random state."""
    np.random.seed(seed)
    return np.random.default_rng(seed)


def write_csv(rows: Sequence[Dict[str, Any]], path: str | Path, fieldnames: Optional[Iterable[str]] = None) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        raise ValueError("refusing to write an empty table")
    fields = list(fieldnames) if fieldnames else list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for r in rows:
            writer.writerow({k: r.get(k, "") for k in fields})
    return path


def write_json(obj: Dict[str, Any], path: str | Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, ensure_ascii=False)
    return path


def git_revision() -> str:
    try:
        out = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
            capture_output=True, text=True, timeout=5,
        )
        return out.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def environment() -> Dict[str, str]:
    return {
        "python": sys.version.split()[0],
        "numpy": np.__version__,
        "platform": platform.platform(),
        "git": git_revision(),
        "timestamp": datetime.now().isoformat(timespec="seconds"),
        "seed": "see config/parameters.yaml: random_seed",
    }


class RunLog:
    """Tiny append-only logger so every number in the paper is traceable."""

    def __init__(self, name: str):
        ensure_dirs()
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.path = LOGS / f"{name}_{stamp}.log"
        self._fh = self.path.open("w", encoding="utf-8")
        self.info(f"run {name} @ {stamp}")
        for k, v in environment().items():
            self.info(f"  {k}: {v}")

    def info(self, msg: str) -> None:
        line = f"{datetime.now().strftime('%H:%M:%S')} | {msg}"
        print(line)
        self._fh.write(line + "\n")
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()
