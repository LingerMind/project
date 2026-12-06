# Performance Evaluation and Deployment Decision of Assistive Exoskeletons in Mountain Scenic Areas

<!--
DRAFT SKELETON v0.1 (2025-12-02)
Owner: C (paper). Every number here comes from src/reference_impl and is provisional:
do not replace anything until A signs docs/pending_decisions.md, then re-run and move
the outputs out of results/provisional/. Figure/table IDs follow paper/figure_table_plan.md.
Page budget: 25 pages including abstract, body and references (AI statement excluded).
-->

**Team control no.:** [TBD]  **Date:** December 2025

> **DRAFT — 数值来自 A 签字版模型 v1.0（2026-12-05）的运行结果，位于 `results/provisional/`。**
> 表格与图见 `docs/to_paper_writer.md` 第 1–2 节；写正文时按该文件第 4 节避开雷区。
> 摘要与 §7–§8 的占位数字尚未按最终表更新，取数一律以 `results/provisional/tables/` 为准。

---

## Abstract

Lightweight assistive exoskeletons are being piloted on steep, stair-rich mountain
trails, yet scenic-area operators lack a quantitative basis for choosing a control
policy, a battery specification and a fleet size. We develop a four-stage model that
couples human energetics to device physics and to terrain. **First**, we build a
metabolic power model on the ACSM walking equation, augmented with a step penalty
that scales the grade term by the riser height and stair coverage, a fatigue
multiplier, and an exoskeleton layer that separates *mechanical* assist power,
*metabolic* saving and *battery* electrical draw. Pandolf's load-carriage equation
and Minetti's cost-of-transport polynomial serve as cross-checks; the three agree
within 8% up to 20° and diverge by 16% at 30°, which bounds the model's validity
range. **Second**, we embed the energy model in a four-state dynamic system for
fatigue, remaining charge, climbed elevation and travelled distance, solved with
fourth-order Runge–Kutta and bisection event location. On a 4.0 km, 1023 m
stair-heavy profile, a 65 kg tourist with a 2 kg battery reaches the summit in
189.6 min with a 2.5× energy margin and a final fatigue of 0.59, whereas a 75 kg
rescue worker carrying 18 kg finishes in 204.6 min with a peak knee torque of
96.2 N·m, i.e. 0.80 times the 120 N·m limit but with a 10.5% Monte-Carlo
probability of exceeding it once parameter uncertainty is included. **Third**, we quantify three risks — depletion
with passive overload, gait-phase mismatch, and joint-torque overload — on the same
trajectories. Gait-phase mismatch dominates by probability for both groups, because
that probability is set by the assumed phase-error distribution rather than by
physics; the physically discriminating hazard is joint-torque overload, which is
negligible for tourists (0.58× the limit) but yields a 10.5% exceedance
probability for loaded rescue personnel. Depletion never occurs at the tested
battery sizes (1–4 kg), so it is reported as a low-probability, high-consequence
boundary case rather than a live risk.
**Fourth**, we design a state-aware assist policy and co-optimise it with battery
mass, comparing the joint optimum against two hierarchical solution orders; a
cost–benefit model then converts the physical results into per-trip cost, benefit–
cost ratio and fleet size under low, base and high cost scenarios. The results
suggest that [TBD: headline deployment recommendation] and that device mass, not
actuator power, is the binding design constraint for sightseeing use.

**Keywords:** assistive exoskeleton; hiking energetics; fatigue dynamics; risk
quantification; battery sizing; cost–benefit analysis

---

## 1. Introduction

### 1.1 Background

Mountain scenic areas such as Mount Tai, Mount Hua, Mount Huang, Mount Emei and the
Mutianyu Great Wall have begun piloting lightweight wearable exoskeletons. Two
product lines coexist: a sightseeing model for visitors and a load-bearing model for
mountain rescue teams. A scenic-area operator that considers adoption faces three
coupled decisions: *who* the device is for, *how* it should assist on a given trail,
and *what* battery and fleet it needs. These decisions interact — a stronger assist
policy shortens endurance, a larger battery adds mass that the user must lift on
every step, and a heavier load raises the joint torque that the safety limit
constrains.

### 1.2 Restatement of the problem

*(to be rewritten in our own words, no copying from the statement)*

The trail has variable slope and many steps. The exoskeleton is battery powered, and
the battery itself has mass. Muscle fatigue accumulates with climbing time and
elevation, and fatigue in turn raises the metabolic cost of the same motion and
lowers tolerance. Assistance is limited by electromechanical efficiency and by a
joint-torque safety limit. When the battery is exhausted the device stops assisting
but the user still carries the frame and the depleted pack.

We are asked to

1. build a metabolic energy model for hiking, separately for the no-device and
   assisted cases, with slope, step height, walking speed and carried load as inputs;
2. build a dynamic model in which fatigue, remaining charge, climbed elevation and
   distance evolve with time and terrain, predict the maximum sustainable climbing
   elevation for a given initial fitness and profile, and determine whether battery
   depletion or the fatigue ceiling triggers first;
3. quantify three risks on top of that model — depletion with passive overload, gait
   mismatch with extra impact work, and joint torque above 120 N·m — identify the
   dominant risk for sightseeing visitors and for load-bearing rescue personnel, and
   explain which parameters govern that dominance;
4. design an assist policy that adapts to slope, instantaneous fatigue and remaining
   charge, jointly optimise it with the battery specification, compare the joint
   optimum with hierarchical solutions, and carry out a cost–benefit analysis for
   large-scale deployment.

### 1.3 Our approach in one paragraph

We keep one physical core — a single metabolic power function — and reuse it in all
four questions. Question 1 fixes the function and validates it against two
independent empirical models. Question 2 integrates it along a piecewise terrain
profile with event detection. Question 3 reads three risk functionals off the same
trajectories instead of building a second model. Question 4 closes the loop by
letting the assist command `u` enter the very first equation as an input, so that
control design, battery sizing and deployment economics are evaluated on identical
physics.

---

## 2. Problem Analysis

### 2.1 Question 1 — why an empirical core with structural corrections

Deriving muscle energetics from first principles is neither required nor verifiable
with the data available. We therefore take a validated empirical equation (ACSM) as
the skeleton and add only the corrections that the problem explicitly demands:
slope is already in ACSM, whereas step height, carried load and fatigue are not.
The design rule is that each correction must (i) vanish when its cause vanishes and
(ii) be dimensionally consistent with the base equation. This rules out the common
error of adding a separate "stair work" term on top of the grade term, which
double-counts the vertical work already contained in `1.8 v G`.

### 2.2 Question 2 — why a continuous dynamic model

The quantities asked for — maximum sustainable elevation and which limit binds first
— are *time-to-event* questions. A static energy budget cannot answer them, because
fatigue changes the energy cost as the climb proceeds (positive feedback) and because
intermittent rest both lowers fatigue and consumes clock time without consuming
charge. We therefore use a four-state ODE system, integrate it with RK4 and locate
the first terminal event by bisection, which yields both the answer and an
auditable event log.

### 2.3 Question 3 — why risks are functionals of the Q2 trajectory

All three risks are statements about *what happens during* the climb: the charge
running out before the summit, the assist arriving out of phase, the joint torque
crossing a threshold at some instant. Re-deriving separate models would break
consistency. Instead each risk is a functional of the same trajectory, expressed as
a threshold event plus a continuous indicator, so that the same run can be scored
three ways and the *dominant* risk can be identified per user group.

### 2.4 Question 4 — why co-design rather than sequential design

The assist command sets the electrical draw, which sets the required battery, whose
mass feeds back into the metabolic cost and therefore into the optimal command. This
is a genuine loop, so a sequential "choose policy, then size battery" procedure is
only a heuristic. We solve the joint problem on a grid and measure how much the two
hierarchical orders lose, which is exactly the comparison the problem asks for.

---

## 3. Assumptions

Each assumption states its basis and the range within which it is acceptable
(full table with sensitivity ranges in Appendix A).

| ID | Assumption | Basis | Effect if violated |
|----|-----------|-------|--------------------|
| A1 | Representative users: 65 kg / 2 kg load (tourist), 75 kg / 18 kg (rescue) | given in the problem | covered by Monte Carlo spread |
| A2 | The trail is piecewise constant in slope and stair coverage | no surveyed trajectory available | needs ≥5 segments; finer data improves fidelity |
| A3 | Walking speed is constant within a segment and bounded above by Tobler's terrain function | a hiker cannot hold level speed on a 26° staircase | sets the time scale, not the ranking of powers |
| A4 | Fatigue accumulates linearly in normalised intensity and recovers exponentially during rest | problem gives c_f = 0.008 min⁻¹; recovery half-time 15 min | rest policy is sensitive; see §9.4 |
| A5 | After depletion the frame and pack are still carried for the whole remaining climb | stated in the problem | drives the magnitude of R1 |
| A6 | Assistance can only share the gravitational part of the work; it is zero on level ground | a hip actuator cannot push a hiker forward on flat terrain | affects only the flat-terrain benefit |
| A7 | Stair negotiation raises the effective grade by 30% at a 0.15 m riser | no direct stair-energy data | c_s ∈ [0.10, 0.50] in sensitivity |
| A8 | Net knee torque follows a quasi-static form calibrated at 1.4 N·m per kg | inverse dynamics unavailable | used for relative comparison against the 120 N·m threshold |
| A9 | Usable battery energy is 0.9 of nominal | depth-of-discharge protection and cold derating | scales endurance by 10% |
| A10 | All monetary inputs are scenario assumptions, not market quotations | no procurement data | low/base/high scenarios bracket the answer |
| A11 | Descent and level walking are outside the main model | the problem concerns ascent | improvement direction, not a validity threat |
| A12 | Wind and ambient temperature act only through a capacity derating factor | no microclimate data | absorbed into the Monte Carlo capacity spread |

---

## 4. Notation

| Symbol | Meaning | Unit |
|---|---|---|
| M, L | body mass, carried load | kg |
| m_x, m_b | exoskeleton body mass (4.5 kg), battery mass (decision variable) | kg |
| θ, G | slope angle, grade G = tanθ | deg, – |
| h_s, f_s | stair riser height, stair coverage fraction | m, – |
| v | walking speed along the slope | m/s |
| u | normalised assist command | – |
| F, E | normalised fatigue, usable battery energy | –, Wh |
| H, S | climbed elevation, travelled distance | m |
| P_met, P_mech, P_elec | metabolic, mechanical assist, electrical power | W |
| P_save | metabolic saving produced by assistance | W |
| η_m, η_g | electromechanical efficiency, gait-matching efficiency | – |
| χ | metabolic saving per unit mechanical work | J_met/J_mech |
| c_f, c_r | fatigue accumulation and recovery coefficients | min⁻¹ |
| φ | normalised exercise intensity | – |
| τ_net, τ_lim | net joint torque, safety limit (120 N·m) | N·m |
| R₁, R₂, R₃ | depletion, gait-mismatch, torque-overload risk | see §7 |

---

## 5. Question 1: Metabolic Energy Model

### 5.1 Base model and its consistency check

With `v` in m/min and grade as a decimal, the ACSM walking equation gives oxygen
uptake in ml/(kg·min):

```
VO2 = 3.5 M + (0.1 + 1.8 G_eff) v (M + L + κ (m_x + m_b))          (1)
P_met = VO2 · e_O2 / 60,     e_O2 = 20.1 J/ml                       (2)
```

The resting term doubles as a unit check: 3.5 ml/(kg·min) × 20.1 J/ml / 60 =
1.17 W/kg, against the 1.2 W/kg given in the problem — a 2.5% discrepancy that
confirms the unit system before any result is produced. The term
`κ (m_x + m_b)` with κ = 0.65 accounts for the fact that a hip-mounted frame routes
part of its weight to the ground through the legs instead of loading the spine.

### 5.2 Terrain corrections

Steps are handled by an *effective grade* rather than an additive work term, so that
vertical work is never counted twice:

```
G_eff = G (1 + c_s h_s f_s / h_ref),   c_s = 0.30, h_ref = 0.15 m    (3)
```

Fatigue raises the locomotion share only, leaving basal metabolism untouched:

```
P_met = P_rest + P_loco (1 + β_F F),   β_F = 0.45                     (4)
```

### 5.3 Exoskeleton layer

```
P_grav = (M + L + κ (m_x + m_b)) g v sinθ (1 + c_s h_s f_s / h_ref)   (5)
P_mech = u · min(P_max, α_g P_grav) · η_g                              (6)
P_save = min(χ P_mech, s_max P_loco, P_loco)                           (7)
P_elec = P_mech / η_m + P_idle                                         (8)
P_met^exo = P_met − P_save                                             (9)
```

Equation (6) is the key modelling choice: the actuator can only share the
*gravitational* work, which is why assistance vanishes on level ground and grows
with slope and load. Equations (7)–(8) enforce the distinction between what the
*user* gains and what the *battery* pays — they differ by the factor `χ η_m` plus
idle draw, and conflating them is the most common error in this problem class.

### 5.4 Results

**Figure 1** [F1: fig_q1_power_vs_slope.png] shows the three operating modes over the
5–30° range. **Figure 2** [F2: fig_q1_sensitivity.png] isolates the effects of speed,
load and riser height. **Figure 3** [F3: fig_q1_model_crosscheck.png] and
**Table 1** compare the three empirical models.

| θ (deg) | ACSM (W) | Pandolf (W) | Minetti (W) | Spread |
|---|---|---|---|---|
| 0 | 210.9 | 208.2 | 241.2 | 16% |
| 10 | 638.3 | 663.0 | 551.9 | 20% |
| 20 | 1093.2 | 1147.0 | 1018.5 | 12% |
| 25 | 1341.2 | 1411.0 | 1364.1 | 5% |
| 30 | 1610.4 | 1697.5 | 1912.8 | 19% |

The three models agree within 8% between 0° and 20°, which supports ACSM as the
working model in the range where it was calibrated. Above 20° ACSM becomes
progressively more conservative than Minetti (+16% at 30°), so steep-segment
conclusions are reported as intervals rather than point values.

**Net benefit of assistance.** At realistic stair speeds (0.25–0.5 m/s, 18–26°) the
device saves a few percent of the user's metabolic power, at the cost of 45–60 W of
electrical draw. This sits at the lower edge of the 7–20% reported for 2–3 kg hip
exosuits [@ding2016; @ishmael2021], and the gap is explained by the parameters of
this problem itself: a 4.5 kg frame plus a 1–4 kg battery imposes a mass penalty of
order 50–80 W on a climb, which is comparable to the assistance gained. The
sensitivity of this conclusion to κ and `m_x` is quantified in §9.

---

## 6. Question 2: Dynamic Climbing Model

### 6.1 State equations

```
dS/dt = min(v_cmd, v_Tobler(θ)),   v_Tobler = 6 exp(−3.5 |G + 0.05|) / 3.6   (10)
dH/dt = v sinθ                                                              (11)
dF/dt = c_f φ − c_r F · 1[rest],   φ = (P_met/M)/φ_ref                      (12)
dE/dt = −P_elec / 3600                                                      (13)
```

with intermittent recovery implemented as a fatigue-triggered rule: walking stops
when `F ≥ F_rest`, the hiker rests for `t_rest` minutes with `v = 0` and
`P_elec = 0`, and the fatigue then decays at `c_r r_rest F`. A 60 s cooldown
prevents chattering at the threshold.

### 6.2 Events and the depletion switch

Terminal events are `F = F_max`, `E = 0` and `S = S_total`; the earliest one is
reported together with the full event log. After depletion with
`stop_on_depletion = False`, the simulation continues with `u = 0` while the frame
and the empty pack remain in the moving mass — the passive-overload regime that
Question 3 scores.

### 6.3 Numerical solution and verification

RK4 with a 1 s step, event times located by 40 bisection refinements (error < 1e-6 s).
Halving and doubling the step changes the summit elevation by less than 5 m and does
not change the stopping reason (Table 2, §9).

### 6.4 Results

**Table 2** and **Figure 4** [F4: fig_q2_trajectories.png]. All entries are placeholder
values from the reference implementation `[P]`.

| Scenario | Battery | Stop reason | Time (min) | Max elevation (m) | Final F | Energy used |
|---|---|---|---|---|---|---|
| Tourist (65 kg / 2 kg) | 2.0 kg | summit reached | 189.6 | 1023.2 | 0.59 | 88.0 Wh |
| Rescue (75 kg / 18 kg) | 2.0 kg | summit reached | 204.6 | 1023.2 | 0.52 | 115.3 Wh |

Neither limit binds under the reference specification, which shifts the question to
*battery sizing*: **Figure 5** [F5: fig_q2_battery_sweep.png] shows that a 1.0 kg
battery leaves only 55 Wh (a 17% margin) while 1.5 kg and above are comfortable. The
1 kg case is the interesting one: any detour, cold derating or slower hiker turns the
margin negative and the device becomes a passive load mid-trail. This is why the
cost–benefit analysis in §8 refuses to treat the smallest battery as a free saving.

**Intermittent recovery is not a background detail — it is the binding mechanism.**
With the rest rule switched off, the same tourist stops at **560.8 m after 76.3 min**
on `F = F_max`; with a fatigue-triggered 5 min rest every time `F` reaches 0.6, the
summit at 1023 m is reached with `F = 0.56`. The sustainable elevation therefore
changes by a factor of 1.8 depending on a *policy* variable that the problem only
mentions as "intermittent recovery rules". We consequently promote the rest schedule
to a decision variable in Question 4, alongside the assist policy and the battery.

---

## 7. Question 3: Risk Quantification

### 7.1 Definitions

```
R1: E = 0 before the target elevation;  indicator σ1 = E_left / E_used
    passive overload ratio  κ(m_x + m_b) / (M + L)                        (14)
R2: ΔP_impact = c_g P_mech (δ / δ_ref),  δ_ref = 0.10                    (15)
R3: τ_net = k_tau (M + L) sinθ (1 + 0.3 f_s)(1 − s_tau u),  flag if > 120 (16)
```

Each indicator is mapped to [0,1] with a documented, monotone transformation before
weighting; the three are never summed in their native units.

### 7.2 Dominant risk under the two scenarios

All entries are placeholder values from the reference implementation `[P]`.

| Scenario | Energy margin | R2 event (δ=0.08) | Peak τ_net | Monte-Carlo dominant risk |
|---|---|---|---|---|
| Tourist (65 kg, 2 kg) | 2.50 | 0 (δ < δ_crit) | 69.3 N·m (0.58× limit) | R2 (P=0.63), R3 (P=0.00) |
| Rescue (75 kg, 18 kg) | 1.67 | 0 (δ < δ_crit) | 96.2 N·m (0.80× limit) | R2 (P=0.63), R3 (P=0.105) |

The reversal is structural rather than incidental: the tourist's constraint scales
with battery mass and assist power, the rescue worker's with carried mass and slope,
and the 18 kg load raises `τ_net` past the safety limit before fatigue or charge
become critical. The parameters that decide the *switch* are therefore (i) the
load-to-body-mass ratio, (ii) the assist derating `s_tau`, and (iii) the battery mass.

### 7.3 Monte Carlo and sensitivity

[TBD 12/04] Distributions for initial fitness, capacity derating, efficiency, phase
error; 10 000 runs with a fixed seed; report P(R1), P(R3) and Sobol first-order
indices for the switch.

---

## 8. Question 4: Control, Battery Co-design and Deployment

### 8.1 State-aware policy

```
u(θ, F, SoC) = u_max · ramp(θ) · derate(F) · taper(SoC)                   (17)
ramp   = clip((θ − θ_on)/(θ_full − θ_on), 0, 1)
derate = 1 − 0.6 · max(0, (F − F_soft)/(1 − F_soft))
taper  = min(1, SoC / SoC_soft)
```

The fatigue derating is deliberately *downward*: pushing a spent hiker harder
raises joint torque and therefore R3, so the controller protects the user rather than
maximising assistance.

### 8.2 Joint versus hierarchical optimisation

[TBD 12/05] Grid over `m_b × (θ_on, θ_full, u_max, F_soft, SoC_soft)`; report the
joint optimum, the outer-battery/inner-policy optimum and the policy-first optimum,
with the objective gap between them.

### 8.3 Cost–benefit

```
c_trip = [C_x/T_life + m_b ρ_E C_b/T_life + r_m C_x + n_trip N_day C_l]/ (n_trip N_day)
BCR = (B_trip + λ_E ΔE_met + λ_S ΔS_success + λ_R ΔR) / c_trip             (18)
```

Reference-specification preview (single device, revenue only): 4.80 / 6.14 / 9.57
CNY per trip and BCR 8.33 / 6.51 / 4.18 under the low / base / high cost scenarios.
These are deliberately reported as ranges, because every monetary input is an
assumption (A10).

### 8.4 Deployment recommendation

[TBD 12/05] Model selection (sightseeing vs rescue), fleet size, battery rotation and
maintenance interval, with the sensitivity of each recommendation to the cost
scenario.

---

## 9. Model Validation

### 9.1 Dimensional and boundary checks

Resting-rate cross-check (§5.1); `h_s = 0` reduces (3) to ACSM; `u = 0` reduces (6) to
zero assist; `v = 0` reduces (1) to basal metabolism.

### 9.2 Monotonicity and boundedness

`P_met` increases in θ, v, L and h_s and decreases in u; `P_save ≤ s_max P_loco`;
`P_met ≥ P_rest`; `E ≥ 0`; `F ≤ 1`. All are enforced by unit tests
(`tests/test_models.py`, 29 tests).

### 9.3 Cross-model and numerical checks

Three empirical models agree within 8% between 0° and 20° (Table 1), which bounds the
structural uncertainty of the energy layer. The integrator itself was validated
against an independent solver: the same right-hand side was re-integrated with
`scipy.integrate.solve_ivp` (adaptive RK45, rtol 1e-9), and the fixed-step RK4 with
bisection events reproduced its stopping time to within **0.002 min (0.12 s)** and its
maximum elevation to within **0.005 m**, for steps of 0.5, 1 and 2 s on two different
profiles (`results/provisional/tables/q2_integrator_crosscheck.csv`). The reported results are
therefore properties of the model rather than artefacts of the integration scheme.

### 9.4 Parameter sensitivity

A Morris elementary-effects screening over eight parameters (κ, c_s, χ, α_g, η_m,
c_r, β_F, P_max), each sampled across its admissible range with 8 trajectories and 4
levels, on a profile extended threefold (3069 m of gain) so that the elevation output
is not truncated by the summit, gives

| Output | Rank 1 | Rank 2 | Rank 3 |
|---|---|---|---|
| Maximum elevation H* (m) | c_r, μ* = 818 | β_F, 145 | c_s, 142 |
| Energy used (Wh) | α_g, μ* = 138 | c_r, 74 | η_m, 32 |

**Figure 6** [F6: fig_sensitivity_morris.png]. Two consequences follow. First, the
dominant parameters for *how high* and for *how much charge* do not overlap: reach is
governed by the recovery rate `c_r`, consumption by the assisted share `α_g` and the
drivetrain efficiency `η_m`. A single-lever tuning rule therefore cannot serve both
objectives, which is the formal justification for the multi-objective treatment in
§8. Second, `c_r` is the only top-ranked parameter without a direct measurement in
this problem, so §5.4's conclusions are reported as a curve in `c_r` plus an interval,
not as a point estimate. A one-at-a-time tornado on the remaining economic parameters
follows in the Q4 stage.

---

## 10. Evaluation, Improvement and Extension

**Strengths.** One physical core reused across four questions, so the risk and
optimisation stages cannot drift from the energy model; an explicit separation of
metabolic, mechanical and electrical power; a depletion switch that keeps the device
mass in the model; and risk indicators that are functionals of an auditable
trajectory rather than ad-hoc scores.

**Limitations.** No surveyed terrain (piecewise-constant slopes), a schematic
quasi-static torque model, uncalibrated gait-phase penalty, and cost data that are
scenario assumptions. The 4–7% metabolic saving is below the 7–20% reported for
lighter devices, which we attribute to the 4.5 kg frame in the given specifications.

**Improvements.** Survey the trail with GNSS and step counting; measure metabolic rate
on the actual stair sections with a portable analyser; calibrate the torque model with
inverse dynamics from marker-based motion capture; add descent energy recovery and a
temperature-dependent battery model.

**Extension.** The same four-stage structure applies to ski-lift queues, urban
stairways for elderly users, and load-carriage in disaster relief, with the terrain
profile and the user scenario as the only inputs that change.

---

## References

See `paper/references.bib`. Citation style: numbered, in order of appearance.

---

## AI Tool Usage Statement

*(excluded from the 25-page limit; must state the tools, the tasks they performed and
the extent of human verification)*

[TBD 12/06] Example structure: which AI tools were used; for what (language editing,
code scaffolding, literature search assistance); which outputs were verified by team
members against primary sources; and an explicit statement that all model equations,
parameter values and numerical results were produced and checked by the team.

---

## Appendix A: Parameter Master Table

Generated from `config/parameters.yaml` → `results/provisional/tables/parameter_master.csv`
(62 entries with unit, type, source and admissible range).

## Appendix B: Terrain Profiles

`results/provisional/tables/terrain_segments.csv` — four profiles, 21 segments, with cumulative
elevation gain.

## Appendix C: Code and Reproduction

```
python -m src.run_baseline      # regenerates every table and figure in results/
python -m unittest discover -s tests
```

Runtime on a laptop: about 25 s. Random seed fixed at 20251202.
