"""Typed access to config/parameters.yaml and config/scenarios.yaml.

Design rules
------------
1. No module may hard-code a physical parameter; everything is read here.
2. ``Params`` exposes ``p("m_body_tourist")`` -> float, and keeps the full
   metadata record so the master table can be exported for the appendix.
3. Scenario entries may reference parameters with the ``"@param_id"`` syntax;
   the reference is resolved once at load time.
"""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

import yaml

ROOT = Path(__file__).resolve().parents[1]
PARAM_FILE = ROOT / "config" / "parameters.yaml"
SCENARIO_FILE = ROOT / "config" / "scenarios.yaml"


class Params:
    """Immutable view over the parameter master table."""

    def __init__(self, records: Iterable[Dict[str, Any]], meta: Optional[Dict] = None):
        self._records: Dict[str, Dict[str, Any]] = {r["id"]: r for r in records}
        self.meta = meta or {}

    # -- access ------------------------------------------------------------
    def __call__(self, param_id: str) -> float:
        return self.value(param_id)

    def value(self, param_id: str) -> float:
        try:
            return self._records[param_id]["value"]
        except KeyError as exc:  # explicit, because silent defaults are deadly
            raise KeyError(f"unknown parameter id: {param_id!r}") from exc

    def record(self, param_id: str) -> Dict[str, Any]:
        return self._records[param_id]

    def range(self, param_id: str) -> List[Any]:
        return self._records[param_id].get("range", [])

    def ids(self) -> List[str]:
        return list(self._records)

    def subset(self, used_in: str) -> List[Dict[str, Any]]:
        return [r for r in self._records.values() if used_in in r.get("used_in", [])]

    # -- reporting ---------------------------------------------------------
    def to_rows(self) -> List[Dict[str, Any]]:
        rows = []
        for r in self._records.values():
            rng = r.get("range", [])
            rows.append(
                {
                    "id": r["id"],
                    "symbol": r.get("symbol", ""),
                    "name_cn": r.get("name_cn", ""),
                    "value": r["value"],
                    "unit": r.get("unit", ""),
                    "type": r.get("type", ""),
                    "source": r.get("source", ""),
                    "range_low": rng[0] if len(rng) == 2 else "",
                    "range_high": rng[1] if len(rng) == 2 else "",
                    "used_in": ";".join(r.get("used_in", [])),
                }
            )
        return rows

    def export_csv(self, path: str | Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = self.to_rows()
        with path.open("w", newline="", encoding="utf-8-sig") as fh:
            writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return path


def _resolve_refs(obj: Any, params: Params) -> Any:
    """Replace "@param_id" strings by their numeric value, recursively."""
    if isinstance(obj, str) and obj.startswith("@"):
        return params(obj[1:])
    if isinstance(obj, dict):
        return {k: _resolve_refs(v, params) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_resolve_refs(v, params) for v in obj]
    return obj


def load_params(path: str | Path = PARAM_FILE) -> Params:
    with open(path, "r", encoding="utf-8") as fh:
        doc = yaml.safe_load(fh)
    return Params(doc["parameters"], doc.get("meta"))


def load_scenarios(params: Params, path: str | Path = SCENARIO_FILE) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        doc = yaml.safe_load(fh)
    return _resolve_refs(doc, params)


class Config:
    """Convenience bundle: params + scenarios in one object."""

    def __init__(self, param_path: str | Path = PARAM_FILE, scenario_path: str | Path = SCENARIO_FILE):
        self.params = load_params(param_path)
        self.scenarios = load_scenarios(self.params, scenario_path)

    def __getitem__(self, key: str) -> Any:
        return self.scenarios[key]

    @property
    def version(self) -> str:
        return self.params.meta.get("version", "unknown")
