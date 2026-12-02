"""Piecewise-constant terrain profile.

The trail is described as a list of segments in the along-slope coordinate
``s`` (metres).  Every segment carries
    slope_deg      slope angle theta_i [deg]
    step_height    riser height h_s [m]
    step_fraction  fraction of the segment length covered by steps [-]

``s`` is measured along the walking surface, therefore
    dH/ds = sin(theta),   dX/ds = cos(theta)
and the total elevation gain of a profile is  sum_i L_i * sin(theta_i).

Step consistency: for a stair segment the riser/going ratio must satisfy
tan(theta) ~ h_s / d_s.  With the default h_s = 0.15 m and theta = 22 deg the
implied going is 0.37 m, which is realistic for outdoor stone steps.  Profiles
whose implied going falls outside [0.20, 0.60] m are flagged by ``validate``.
"""

from __future__ import annotations

import csv
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from .units import grade_from_deg

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_TERRAIN_FILE = ROOT / "data" / "terrain_scenarios.csv"


@dataclass(frozen=True)
class Segment:
    seg_id: int
    s_start: float
    length: float
    slope_deg: float
    step_height: float = 0.0
    step_fraction: float = 0.0
    surface: str = "stone_path"
    note: str = ""

    @property
    def s_end(self) -> float:
        return self.s_start + self.length

    @property
    def grade(self) -> float:
        return grade_from_deg(self.slope_deg)

    @property
    def elevation_gain(self) -> float:
        return self.length * math.sin(math.radians(self.slope_deg))

    @property
    def effective_step_height(self) -> float:
        """Step height weighted by how much of the segment is actually stairs."""
        return self.step_height * self.step_fraction


class TerrainProfile:
    """Immutable piecewise terrain, queryable at any along-slope position."""

    def __init__(self, segments: List[Segment], profile_id: str = "custom"):
        if not segments:
            raise ValueError("a terrain profile needs at least one segment")
        self.segments = sorted(segments, key=lambda x: x.s_start)
        self.profile_id = profile_id

    # ------------------------------------------------------------------ build
    @classmethod
    def from_csv(cls, profile_id: str, path: str | Path = DEFAULT_TERRAIN_FILE) -> "TerrainProfile":
        path = Path(path)
        rows = []
        with path.open("r", encoding="utf-8-sig") as fh:
            for row in csv.DictReader(fh):
                if row["profile_id"].strip() != profile_id:
                    continue
                rows.append(
                    Segment(
                        seg_id=int(row["seg_id"]),
                        s_start=float(row["s_start_m"]),
                        length=float(row["length_m"]),
                        slope_deg=float(row["slope_deg"]),
                        step_height=float(row["step_height_m"]),
                        step_fraction=float(row["step_fraction"]),
                        surface=row.get("surface", "").strip(),
                        note=row.get("note", "").strip(),
                    )
                )
        if not rows:
            raise KeyError(f"profile_id {profile_id!r} not found in {path}")
        return cls(rows, profile_id)

    # ----------------------------------------------------------------- query
    @property
    def total_length(self) -> float:
        return self.segments[-1].s_end

    @property
    def total_gain(self) -> float:
        return sum(seg.elevation_gain for seg in self.segments)

    def at(self, s: float) -> Segment:
        """Segment containing position ``s`` (clamped at both ends)."""
        if s <= 0.0:
            return self.segments[0]
        for seg in self.segments:
            if s < seg.s_end:
                return seg
        return self.segments[-1]

    def elevation_at(self, s: float) -> float:
        """Cumulative elevation gain from the trail head to position ``s``."""
        s = min(max(s, 0.0), self.total_length)
        gain = 0.0
        for seg in self.segments:
            if s <= seg.s_start:
                break
            covered = min(s, seg.s_end) - seg.s_start
            if covered > 0:
                gain += covered * math.sin(math.radians(seg.slope_deg))
            if s <= seg.s_end:
                break
        return gain

    def position_of_elevation(self, h: float) -> Optional[float]:
        """Inverse of ``elevation_at``; None if the profile never reaches ``h``."""
        if h > self.total_gain + 1e-9:
            return None
        acc = 0.0
        for seg in self.segments:
            if acc + seg.elevation_gain >= h:
                remaining = h - acc
                return seg.s_start + remaining / max(math.sin(math.radians(seg.slope_deg)), 1e-9)
            acc += seg.elevation_gain
        return self.total_length

    def segments_above(self, s: float) -> List[Segment]:
        return [seg for seg in self.segments if seg.s_end > s]

    # -------------------------------------------------------------- validate
    def validate(self) -> List[str]:
        """Return a list of warnings; empty list means the profile is clean."""
        warns: List[str] = []
        if abs(self.segments[0].s_start) > 1e-9:
            warns.append(f"profile starts at s={self.segments[0].s_start}, expected 0")
        for prev, cur in zip(self.segments, self.segments[1:]):
            if abs(prev.s_end - cur.s_start) > 1e-6:
                warns.append(
                    f"gap/overlap between seg {prev.seg_id} (ends {prev.s_end:.1f}) "
                    f"and seg {cur.seg_id} (starts {cur.s_start:.1f})"
                )
        for seg in self.segments:
            if seg.length <= 0:
                warns.append(f"seg {seg.seg_id}: non-positive length")
            if not (0.0 <= seg.slope_deg <= 45.0):
                warns.append(f"seg {seg.seg_id}: slope {seg.slope_deg} deg outside [0,45]")
            if not (0.0 <= seg.step_fraction <= 1.0):
                warns.append(f"seg {seg.seg_id}: step_fraction outside [0,1]")
            if seg.step_height < 0:
                warns.append(f"seg {seg.seg_id}: negative step height")
            if seg.step_height > 0 and seg.step_fraction >= 0.8 and seg.slope_deg > 1e-6:
                going = seg.step_height / grade_from_deg(seg.slope_deg)
                if not (0.20 <= going <= 0.60):
                    warns.append(
                        f"seg {seg.seg_id}: implied stair going {going:.2f} m is unusual "
                        f"(h_s={seg.step_height}, theta={seg.slope_deg}); check consistency"
                    )
        return warns

    # --------------------------------------------------------------- export
    def to_rows(self) -> List[Dict[str, float]]:
        rows, acc = [], 0.0
        for seg in self.segments:
            rows.append(
                {
                    "profile_id": self.profile_id,
                    "seg_id": seg.seg_id,
                    "s_start_m": seg.s_start,
                    "s_end_m": seg.s_end,
                    "length_m": seg.length,
                    "slope_deg": seg.slope_deg,
                    "grade": seg.grade,
                    "step_height_m": seg.step_height,
                    "step_fraction": seg.step_fraction,
                    "elevation_gain_m": seg.elevation_gain,
                    "cumulative_gain_m": acc + seg.elevation_gain,
                }
            )
            acc += seg.elevation_gain
        return rows


def available_profiles(path: str | Path = DEFAULT_TERRAIN_FILE) -> List[str]:
    with Path(path).open("r", encoding="utf-8-sig") as fh:
        return sorted({row["profile_id"] for row in csv.DictReader(fh)})


def tobler_speed_mps(theta_deg: float, v_t: float = 6.0, k_t: float = 3.5) -> float:
    """Tobler's hiking function: terrain-limited walking speed [m/s].

    v = v_t * exp(-k_t * |S + 0.05|)  [km/h],  S = tan(theta)
    The +0.05 offset makes the fastest speed occur on a slight downhill.
    Used as a *physical upper bound* on the commanded speed: a hiker cannot keep
    walking at 1.0 m/s on a 26 deg staircase.
    """
    s = grade_from_deg(theta_deg)
    kmh = v_t * math.exp(-k_t * abs(s + 0.05))
    return kmh / 3.6


def repeat_profile(profile: TerrainProfile, times: int = 3, suffix: str = "_x") -> TerrainProfile:
    """Stack a profile end-to-end ``times`` times.

    Needed because ``H_max`` saturates at the summit of a short trail: a hiker who
    is still fresh at the top tells us nothing about the sustainable limit.  The
    extended profile lets the simulation run until fatigue or charge actually binds,
    which is the quantity Question 2 asks for.
    """
    if times < 1:
        raise ValueError("times must be >= 1")
    segs = []
    offset = 0.0
    for k in range(times):
        for seg in profile.segments:
            segs.append(
                Segment(
                    seg_id=len(segs) + 1,
                    s_start=offset + seg.s_start,
                    length=seg.length,
                    slope_deg=seg.slope_deg,
                    step_height=seg.step_height,
                    step_fraction=seg.step_fraction,
                    surface=seg.surface,
                    note=f"{seg.note} (lap {k + 1})",
                )
            )
        offset += profile.total_length
    return TerrainProfile(segs, f"{profile.profile_id}{suffix}{times}")
