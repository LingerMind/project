from __future__ import annotations

from typing import Dict

from ..config import Params


class PatchedParams:
    def __init__(self, base: Params, overrides: Dict[str, float]):
        object.__setattr__(self, "_base", base)
        object.__setattr__(self, "_ovr", dict(overrides))

    def __call__(self, param_id: str) -> float:
        ovr = object.__getattribute__(self, "_ovr")
        if param_id in ovr:
            return float(ovr[param_id])
        return object.__getattribute__(self, "_base")(param_id)

    def __getattr__(self, item):
        return getattr(object.__getattribute__(self, "_base"), item)

    def range(self, param_id: str):
        ovr = object.__getattribute__(self, "_ovr")
        base = object.__getattribute__(self, "_base")
        return [float(ovr[param_id]), float(ovr[param_id])] if param_id in ovr else base.range(param_id)
