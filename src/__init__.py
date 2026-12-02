"""Assistant exoskeleton project (MCM/ICM 2026 style problem).

Modules
-------
units       unit conventions and conversions
config      typed access to the parameter master table and scenarios
terrain     piecewise trail profiles, Tobler speed bound
metabolism  Q1 metabolic power: ACSM / Pandolf / Minetti + step, fatigue, assist
dynamics    Q2 RK4 climb simulation with event detection
risks       Q3 three risk indicators
control     Q4 assist policies
optimization Q4 joint vs hierarchical optimisation
economics   Q4 cost-benefit
"""

__version__ = "0.1.0-day1"
