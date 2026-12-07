# 模型说明书 v1.2（A 定案 / B 实现）

> 依据：《A→B 最终模型与参数交接说明 V1.0》《最终模型公式说明 V2》，以及 **《A类问题执行定案 V1》（2026-12-07）**。
> v1.2 落地了 A 对 A1–A8 的最终拍板：新增 c_imp 与 δ 进轨迹（A4）、扭矩守卫改下限语义（A2）、
> R3 连续 margin 罚（A3）、目标加体能收益项（A1）、T_max 参数化（A6）、策略网格 12 个（A7）、
> F0 扫描（A8）、δ 区间回到 [0.05,0.11]（A5）。
> 本文是**实现口径**的说明书：公式、符号、单位与代码位置的对应关系。论文正文的推导由 A/C 写。
> 任何公式改动须同时改本文与 `config/parameters.yaml` 的 `meta.version`。

---

## 1. Q1 代谢功率（`src/reference_impl/metabolism.py`）

计算顺序（与代码逐行对应）：

```
① v_min = v[m/s] × 60
② G = tanθ ;  G_eff = G·(1 + c_s·h_s·f_s/h_ref)
③ m_move = M + L + κ·(m_x + m_b)·1[设备在身]
④ P_rest = B·M                                     B = 1.2 W/kg（题目给定）
⑤ P_loco = (0.1 + 1.8·G_eff)·v_min·m_move·e_O2/60   e_O2 = 20.1 J/ml
⑥ P_met⁰ = P_rest + P_loco·(1 + β_F·F)
⑦ P_grav = m_move·g·v·sinθ                          ← 不含台阶放大
⑧ P_mech = u·min(P_max, α_g·P_grav)·η_g
⑨ P_save = min(χ·P_mech, s_max·P_loco, P_loco)
⑩ P_elec = P_mech/η_m + P_idle
⑪ ΔP_mis = c_imp·u·(δ/d_ref − 1)·P_mech   仅当 δ>d_ref 且 设备在身且 u>0
⑫ P_met^exo = P_met⁰ − P_save + ΔP_mis
```

ΔP_mis 是 A4 新增项：相位失配时人体要额外耗能去对抗时机错误的助力。`c_imp = 0.5`（区间 [0.2,0.8]，
**无文献、纯假设、必做敏感性**）；`d_ref = δ_crit = 0.10`。δ≤d_ref 时 ΔP_mis 恒为 0，所以基准
（δ=0.08）数值不变。`power_breakdown` 返回 dict 里另给 `"P_mismatch"`，轨迹里存成 `P_mismatch` 列。

实现要点（三条最容易写错的地方）：

| 要点 | 说明 | 代码位置 |
|---|---|---|
| 静息项用题目 B，不用 ACSM 3.5 | ACSM 3.5 只在测试里做量纲自检（1.17≈1.2 W/kg） | `_acsm` |
| 台阶只放大代谢坡度项 | `G_eff` 进第⑤步，**不进** `P_grav` | `effective_grade` |
| 三种功率分离 | P_met 人 / P_mech 机械 / P_elec 电池，P_elec ≠ P_save | `power_breakdown` 返回 dict |

交叉验证模型：`_pandolf`（独立单位体系）、`_minetti`（陡坡多项式），仅作对照，不参与主链。

---

## 2. Q2 动力学（`src/reference_impl/dynamics.py`）

```
x = [F, E, H, S]ᵀ
dF/dt = c_f·φ/60 − (c_r·r_rest·F/60)·1[休息]
dE/dt = −P_elec/3600          断电后 0
dH/dt = v·sinθ  (弧度)
dS/dt = v
φ = (P_met/M)/φ_ref
v = max(min(v_cmd, v_Tobler(θ)), v_floor)
E₀ = ρ_E·m_b·SoC₀·η_b
```

* 休息：`F ≥ F_rest` 触发，历时 `t_rest` 分钟，期间 `v=0`、`P_elec=0`（设备关机，A 定案），`dF/dt=−c_r·r_rest·F/60`；恢复后 60 s 冷却。
* 停止事件取最早：`F=F_max` / `E=0` / `S=S_total`；超 `T_max` 记 `time_limit`。
  `T_max` 已参数化（`t_max_hours=8 h`，区间 4–12 h，**运营窗口假设，不是生理停止条件**），
  扫描见 `q2_tmax_sweep.csv`。
* 断电后 `carrying_device` 保持 True、`u=0`、`dE=0`，设备质量仍计入 `m_move`（题目强调的被动负重）。
* 数值：经典 RK4 定步长（默认 1 s）+ 40 次二分事件定位；已与 scipy `solve_ivp`（RTOL 1e-9）对拍。

---

## 3. Q3 风险（`src/reference_impl/risks.py`）

```
τ_net = (M+L)·[k₀ + k₁·sinθ + k₂·f_s]·(1 − s_τ·u)    [N·m]
k₀ = 0.5, k₁ = 0.8, k₂ = 0.66 N·m/kg, s_τ = 0.40
```

* 关节定义：**膝关节、峰值、准静态**（A 定案）。`τ_lim = 120 N·m` 只作比较基准，**不反标定任何系数**。
* R1：断电事件（`E=0` 且未达目标高程）+ 余量比 `E_left/E_used` + 被动超载比 `κ(m_x+m_b)/(M+L)`。
* R2：阈值事件 `δ_phi > δ_crit (= d_ref = 0.10)`；严重度 = 行走期平均助力档位 `ū`；
  另报**失配能量项** ΔP_mis（均值 `r2_mismatch_power_w`、积分 `r2_mismatch_energy_kj`，
  由轨迹 `P_mismatch` 列直接积分得）；概率由 Monte Carlo 统计。
* R3：超载比 `τ_peak/τ_lim`（连续量，用于报数）；合成分量改用 margin 罚
  `s₃ = clip((R3 − 0.8)/0.7, 0, 1)`，即从 80% 阈值起开始计罚；**事件概率 `P(R3>1)` 仍用 `>1`**。
* 合成：三个量纲不同的指标各自映射到 [0,1]，再按场景权重加权；救援偏 R3，观光偏 R1。
* Q4 硬约束：`τ_net ≤ 120` 由 `control.with_torque_limit` 执行。**方向是抬高而非压低**：
  `torque_limit_assist` 返回的是**下限 need**（基础力矩已 ≤ 限值时返回 0），`guarded = max(u, need)`。
  力矩随助力上升而下降，所以安全集是 `u ≥ u_need`；低 SoC 的省电降额与安全冲突时，安全优先。
* 一致性：`monte_carlo` / `run_boundary` / `run_baseline` 全部走同一 `with_torque_limit` 包装，
  否则 MC 的力矩分布会与 Q4 优化口径不一致（MC 会高估 R3）。

---

## 4. Q4 控制、优化与成本（`control.py` / `optimization.py` / `economics.py`）

```
u = π(θ,F,SoC) = u_max·ramp(θ)·g_F(F)·g_SoC(SoC)
J = w_S·S_success + w_B·ΔE_met/B_ref − w_T·T/T_ref − w_E·E_used/E_ref
    − w_R·R_composite − w_C·c_trip/c_ref
s.t. m_b∈[1,4] kg, u∈[0,1], τ_net≤120 N·m
```

* `ΔE_met = E_met(无设备) − E_met(本方案)`，单位 kJ，由**同一候选下的无设备对照仿真**算出
  （`metabolic_kj_no_device`、`metabolic_relief_kj`）；`B_ref = 5000 kJ`，`w_B = 0.20`。
  这一项对应题目明确的"使用者体能收益"，没有它目标函数会奖励"少耗电所以不助力"的方案。
* 策略网格 12 个（`theta_on ∈ {3,6,8,10}`、`u_max ∈ {0.30,0.50,0.60,0.75,0.85,0.90}`），
  7 档电池 × 12 策略 = 84 候选。

* 权重与归一化参考值全部在参数表（`obj_w_*`、`obj_*_ref`），代码无魔法数字。
* 联合优化：电池 × 策略族全交叉网格。
* 分层 A（先电池后策略）：固定默认策略扫电池 → 取最优电池 → 再优化策略。
* 分层 B（先策略后电池）：固定基准电池优化策略 → 取最优策略 → 再扫电池。
* 成本：单台年成本 = 折旧 + 电池 + 维护 + 换电；BCR 分子可加代谢收益/登顶率/风险下降，转换系数 λ 显式传入。

---

## 5. 参数口径

| 类型 | 条数 | 处理 |
|---|---|---|
| given（题目） | 15 | 直接用，冻结 |
| literature（文献） | 14 | 用文献基准值，冻结 |
| derived（推导） | 1 | k₂ = 1.16 − 0.5（Costigan 2002） |
| assumption（团队假设） | 36 | 基准值 + 区间，进敏感性与 MC |
| decision（优化变量） | 9 | m_b、F_rest、t_rest、Q4 五项权重 |
| numerical（数值设置） | 6 | dt、seed、目标归一化参考值 |

合计 **80 条**（given 15 / literature 13 / derived 1 / assumption 36 / decision 9 / numerical 6）。

所有来源写在 `config/parameters.yaml` 的 `source` 字段；文献 DOI 见 `paper/references.bib`。

---

## 6. 校验清单（全部自动化，`tests/test_reference_impl.py`）

| 项 | 断言 |
|---|---|
| 静息项 | `P_rest/M = 1.2 W/kg`，且不随疲劳变化 |
| 台阶 | `f_s=1` 与 `f_s=0` 时 `P_mech` 相等（台阶不改重力功），`P_met` 更大 |
| 平地 | `θ=0` 时 `P_mech=0`、`P_elec=P_idle` |
| 上界 | `P_save ≤ min(χP_mech, s_maxP_loco, P_loco)`；`P_met ≥ P_rest` |
| 功率分离 | 提高 u 时 `P_elec` 与 `P_save` 同增但数值不等 |
| 初值 | `E₀ = ρ_E·m_b·SoC₀·η_b` |
| 边界 | `E≥0`、`F∈[0,1]`、`H≈elevation_at(S)` |
| 休息 | 休息期 `P_elec=0` |
| 断电 | 断电后 `u=0`、`E` 保持 0、设备质量仍在 |
| 极端 | 0.2 kg 必断电；4 kg 高程更大 |
| 数值 | dt=0.5/1/2 s 高程差 <5 m；同种子可复现 |
| 对拍 | RK4 与 solve_ivp：Δt ≤0.05 min、ΔH ≤1 m |
| 力矩 | `knee_torque_coeff` 已不存在；平地基准 `(M+L)k₀`；随 θ/f_s/(M+L) 增、随 u 减 |
| R2 | 事件随 δ 变化（0→1），严重度非常数，合成分数随事件上升 |
| Q4 | `u∈[0,1]`、`τ_net≤120`、联合目标 ≥ 分层目标 |
| A4 失配 | `δ≤0.10` 时 `P_met` 不变且 `P_mismatch=0`；`δ=0.16` 时 `P_met` 上升且增量恰等于 `P_mismatch`；`u=0` 时即使 `δ=0.20` 也不增加 |
| A3 罚项 | `R3=0.8→0`、`R3=1.0→0.2857`、`R3=1.5→1`（单权重下精确值） |
| A2 守卫 | 策略输出 0 时陡阶段（26°/f_s=0.9）必须抬到 need 且 `τ≤120`；策略输出 0.3 时守卫只抬不压 |
| A4 敏感性 | `c_imp` 在名义 δ=0.08 下结构性为零（Morris μ*=0），另做 δ×c_imp 一维扫描；最不利 61.6 kJ（1.15%） |

---

## 7. 变更记录

| 日期 | 版本 | 变更 |
|---|---|---|
| 12/02 | 0.1 | 骨架与参考实现（B 自拟，A 未签） |
| 12/07 | 1.2 | 按《A类问题执行定案 V1》：A4 加 c_imp 与 δ 进轨迹（R2 补失配能量项）；A5 δ 区间回 [0.05,0.11]；A2 守卫改下限语义并统一到 MC/边界/基线；A3 改连续 margin 罚；A1 目标加 wB·ΔE_met/B_ref（含无设备对照仿真）；A6 T_max 参数化并扫描；A7 网格扩到 12 策略；A8 F0 三档扫描 |
| 12/05 | 1.0 | 按 A 交接说明定案：静息项改 B·M；`P_grav` 去 `aug`；`E₀` 乘 η_b；力矩模型改 `(M+L)(k₀+k₁sinθ+k₂f_s)(1−s_τu)`；R2 改阈值事件；删 `knee_torque_coeff` 与 `c_g`；Q4 目标补 risk/cost；新增 Monte Carlo |
