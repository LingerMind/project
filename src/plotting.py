"""Paper-ready figures (English labels, 300 dpi, colorblind-safe palette).

Every function returns the saved path so the runner can log it and the paper can
reference the exact file name.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .io_utils import FIGS, ensure_dirs

# Okabe-Ito colorblind-safe palette
C_BLUE, C_ORANGE, C_GREEN = "#0072B2", "#E69F00", "#009E73"
C_RED, C_PURPLE, C_GREY = "#D55E00", "#CC79A7", "#666666"
MODE_STYLE = {
    "none": dict(color=C_BLUE, ls="-", label="No exoskeleton"),
    "active": dict(color=C_RED, ls="-", label="Exoskeleton assisting"),
    "passive": dict(color=C_GREY, ls="--", label="Passive load (battery empty)"),
}

plt.rcParams.update({
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "font.size": 9,
    "axes.labelsize": 9,
    "axes.titlesize": 9,
    "legend.fontsize": 8,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linewidth": 0.5,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "figure.autolayout": True,
})


def _save(fig, name: str) -> Path:
    ensure_dirs()
    path = FIGS / name
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


# ---------------------------------------------------------------- Q1 ---------
def q1_power_vs_slope(curves: Dict[str, Dict[str, Sequence[float]]],
                      title: str = "",
                      delta: Optional[Dict[str, Dict[str, Sequence[float]]]] = None) -> Path:
    """Left: absolute metabolic power.  Right: relative change vs no exoskeleton.

    A single absolute panel hides a 5% effect behind three near-coincident lines,
    so the relative panel is not decoration -- it is where the finding lives.
    """
    n = 2 if delta else 1
    fig, axes = plt.subplots(1, n, figsize=(3.6 * n, 3.0))
    if n == 1:
        axes = [axes]
    ax = axes[0]
    for label, data in curves.items():
        style = MODE_STYLE.get(label, dict(color=C_PURPLE, ls="-", label=label))
        ax.plot(data["x"], data["y"], lw=1.6, **style)
    ax.set_xlabel("Trail slope $\\theta$ (deg)")
    ax.set_ylabel("Metabolic power (W)")
    if title:
        ax.set_title(title)
    ax.legend(frameon=False)

    if delta:
        ax2 = axes[1]
        for label, data in delta.items():
            style = MODE_STYLE.get(label, dict(color=C_PURPLE, ls="-", label=label))
            ax2.plot(data["x"], data["y"], lw=1.6, **style)
        ax2.axhline(0.0, color="#999999", lw=0.8, ls="-")
        ax2.set_xlabel("Trail slope $\\theta$ (deg)")
        ax2.set_ylabel("Metabolic saving vs no exoskeleton (%)")
        ax2.set_title("Relative effect (positive = saving)")
    return _save(fig, "fig_q1_power_vs_slope.png")


def q1_sensitivity_panels(panels: List[Dict[str, Any]], name: str = "fig_q1_sensitivity.png") -> Path:
    """panels = [{"xlabel":..., "ylabel":..., "title":..., "curves":{label:{x,y}}}]"""
    n = len(panels)
    fig, axes = plt.subplots(1, n, figsize=(3.4 * n, 2.8))
    if n == 1:
        axes = [axes]
    for ax, panel in zip(axes, panels):
        for label, data in panel["curves"].items():
            style = MODE_STYLE.get(label, dict(color=C_PURPLE, ls="-", label=label))
            ax.plot(data["x"], data["y"], lw=1.5, **style)
        ax.set_xlabel(panel["xlabel"])
        ax.set_ylabel(panel["ylabel"])
        ax.set_title(panel["title"])
        ax.legend(frameon=False, fontsize=7)
    return _save(fig, name)


def q1_model_crosscheck(series: Dict[str, Dict[str, Sequence[float]]]) -> Path:
    fig, ax = plt.subplots(figsize=(4.2, 3.0))
    styles = {"acsm": (C_BLUE, "-"), "pandolf": (C_ORANGE, "--"), "minetti": (C_GREEN, ":")}
    for label, data in series.items():
        c, ls = styles.get(label, (C_PURPLE, "-"))
        ax.plot(data["x"], data["y"], color=c, ls=ls, lw=1.6, label=label.upper())
    ax.set_xlabel("Trail slope $\\theta$ (deg)")
    ax.set_ylabel("Metabolic power (W)")
    ax.set_title("Model cross-check, 65 kg, 1.0 m/s, 2 kg load")
    ax.legend(frameon=False)
    return _save(fig, "fig_q1_model_crosscheck.png")


# ---------------------------------------------------------------- Q2 ---------
def q2_trajectories(results: Dict[str, Any]) -> Path:
    """Four stacked panels sharing the time axis."""
    fig, axes = plt.subplots(3, 1, figsize=(4.6, 5.4), sharex=True)
    colors = [C_BLUE, C_RED, C_GREEN, C_PURPLE]
    for (label, res), color in zip(results.items(), colors):
        axes[0].plot(res.t / 60, res.H, color=color, lw=1.5, label=label)
        axes[1].plot(res.t / 60, res.F, color=color, lw=1.5)
        axes[2].plot(res.t / 60, res.E, color=color, lw=1.5)
    axes[0].set_ylabel("Elevation $H$ (m)")
    axes[1].set_ylabel("Fatigue $F$ (-)")
    axes[1].axhline(1.0, color=C_GREY, ls=":", lw=1)
    axes[2].set_ylabel("Battery energy $E$ (Wh)")
    axes[2].set_xlabel("Time (min)")
    axes[0].legend(frameon=False)
    return _save(fig, "fig_q2_trajectories.png")


def q2_battery_sweep(rows: List[Dict[str, Any]]) -> Path:
    fig, ax = plt.subplots(figsize=(4.2, 3.0))
    x = [r["battery_mass_kg"] for r in rows]
    ax.plot(x, [r["time_min"] for r in rows], "-o", color=C_BLUE, lw=1.5, ms=4, label="Duration")
    ax.set_xlabel("Battery mass (kg)")
    ax.set_ylabel("Climb duration (min)")
    ax2 = ax.twinx()
    ax2.plot(x, [r["soc_end"] for r in rows], "-s", color=C_ORANGE, lw=1.5, ms=4, label="Final SoC")
    ax2.set_ylabel("Final state of charge (Wh)")
    ax2.grid(False)
    lines = ax.get_lines() + ax2.get_lines()
    ax.legend(lines, [l.get_label() for l in lines], frameon=False, loc="best")
    return _save(fig, "fig_q2_battery_sweep.png")
