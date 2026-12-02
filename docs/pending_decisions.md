# 待 A 签字的决策清单

> 状态：**全部未经 A 确认**。本文列出的每一条都是 B（代码）为了让接口跑通而替 A 做的决定。
> 位置全部在 `src/reference_impl/` 与 `config/parameters.yaml`，产出在 `results/provisional/`。
> **转正规则**：A 在「A 的答复」列写下确认/修改意见 → B 改代码与参数 → 该条从 `reference_impl` 迁出，
> 对应结果表去掉 provisional 前缀。A 未答复的一律视为占位，不得进入论文。

---

## 1. 公式形式（六个，影响最大）

| 编号 | 位置 | 我写的（占位） | 问题在哪 | A 要给的答复 |
|---|---|---|---|---|
| F1 | `metabolism.effective_grade` | `G_eff = G·(1 + c_s·h_s·f_s/h_ref)`，即台阶把坡度项放大 30% | 这正是 A 的 12/3 任务「台阶高度/比例如何进入模型」。我用"放大坡度项"来避免与坡度做功重复计算，但 30% 没有任何实测支撑 | 台阶用等效坡度、附加功、还是折减步速？系数取多少、依据是什么？ |
| F2 | `metabolism.power_breakdown` | 疲劳只放大运动项：`P = P_rest + P_loco(1+β_F F)`，`β_F=0.45` | 疲劳该放大哪些项、是否饱和，题目只给了 `c_f=0.008/min` | 疲劳的作用位置与函数形式（线性/指数/饱和） |
| F3 | `metabolism.power_breakdown` | 助力只能分担重力做功：`P_mech = u·min(P_max, α_g·P_grav)·η_g`，平地为 0 | "平地不出力"符合直觉但会削弱 Q4 的策略空间；`α_g` 是我的构造 | 助力应随坡度变化还是恒定？是否允许平地助力？ |
| F4 | `metabolism.power_breakdown` | `P_save = min(χ·P_mech, s_max·P_loco, P_loco)`，`χ=1.8 J_met/J_mech` | χ 的量纲我改了三次才对（见 CHANGELOG），它是"每焦耳机械功省多少焦耳代谢"，文献上界约 3 | χ 的取值与依据；三重上限是否保留 |
| F5 | `risks.joint_torque` | `τ = k_τ(M+L)sinθ(1+0.3f_s)(1−s_τ u)`，`k_τ=3.2` | **循环论证**：k_τ 是拿 120 N·m 阈值反标定的，等于用结论推参数。必须先有独立力矩来源 | k_τ 的独立依据（逆动力学/文献），或改用文献峰值力矩表 |
| F6 | `dynamics.deriv` + 休息策略 | `dF/dt = c_f·φ`（φ 以 6 W/kg 归一），`F≥0.6` 休息 5 min，`dF/dt = −c_r·F`，`c_r=0.045` | 恢复方程形式与触发阈值都是我定的；**c_r 是 H\* 的第一敏感参数**（见下表） | 恢复项形式；休息触发条件；c_r 的文献依据 |

> F6 补充：关掉休息时游客只到 560.8 m，开启后登顶 1023 m。**同一个模型差 1.8 倍**，所以 A 对 F6 的答复直接决定 Q2 的答案。

---

## 2. 参数簇（五组，23 个值）

### 2.1 疲劳（影响最大）

| 参数 | 我用的值 | 我为什么这么取 | 已量化的影响 |
|---|---|---|---|
| `c_r` 恢复系数 | 0.045 /min（半衰期 15 min） | 原取 0.012 会让游客每 5 min 就要休息一次，明显不合理，改成 15 min 半衰期 | **H\* 第一敏感参数，μ\* = 818 m**，c_r 从 0.02 到 0.08 会让 H\* 变化数倍 |
| `phi_ref` 强度基准 | 6 W/kg | 约为 60–65% VO₂max | 未单独量化 |
| `beta_F` 疲劳放大 | 0.45 | F=1 时同一动作代谢代价 +45% | H\* 第二敏感，μ\* = 145 m |
| `F_0` 初始疲劳 | 0.05 | 到山门时略有消耗 | 未量化 |
| `r_rest` 休息效率 | 1.0 | 坐姿休息按完全恢复折算 | 未量化 |

### 2.2 台阶

| 参数 | 我用的值 | 说明 |
|---|---|---|
| `c_s` 台阶附加系数 | 0.30 | H\* 第三敏感（μ\* = 142 m）；区间 0.10–0.50，无实测 |
| `h_ref` 参考踢面 | 0.15 m | 景区石阶常见 0.12–0.18 m |
| `f_s` 默认覆盖率 | 0.0 | 实际由 `data/terrain_scenarios_synthetic.csv` 逐段给 |

### 2.3 助力与电池

| 参数 | 我用的值 | 说明 |
|---|---|---|
| `P_max` 额定助力 | 200 W（双腿） | 单腿 60–100 W 估算；区间 100–300 |
| `alpha_g` 可分担重力功 | 0.45 | 髋部只能分担一部分；**耗电量第一敏感参数，μ\* = 138 Wh** |
| `kappa` 自重承载系数 | 0.65 | 设备自重有多少算"背着"；这是净收益正负的关键 |
| `eta_g` 步态匹配 | 0.90 | 相位误差 5–15% 折算 |
| `chi` | 1.8 | 见 F4 |
| `s_max` | 0.35 | 代谢节省硬上限 |
| `P_idle` | 5 W | 传感器+控制待机 |
| `SoC_0` / `eta_b` | 0.9 / 0.95 | 放电深度与放电效率 |

### 2.4 步速与地形尺度

| 参数 | 我用的值 | 说明 |
|---|---|---|
| `v_0` | 1.0 m/s | 命令步速，实际受 Tobler 上限约束 |
| `v_floor` | 0.15 m/s | 防数值奇异的下限 |
| `S_total` / `H_target` | 4000 m / 1023 m | **跟着我编的地形走**，见第 3 节 |
| `dt` | 1 s | 数值参数，已有 0.5/1/2 s 稳定性检验 |

### 2.5 风险（Q3）

| 参数 | 我用的值 | 说明 |
|---|---|---|
| `s_tau` 力矩分担 | 0.40 | 外骨骼承担关节峰值力矩的比例 |
| `delta_phi` 相位误差 | 0.08 周期 | IMU 延迟 60–120 ms |
| `d_ref` / `c_g` | 0.10 / 0.25 | R₂ 的归一基准与冲击系数，**无文献锚点**（开放项 O-3） |

---

## 3. 我编造的两类数据（比参数更危险）

### 3.1 地形剖面 `data/terrain_scenarios_synthetic.csv`

4 条剖面、21 段，坡度 5–30°、踢面 0.13–0.18 m、覆盖率 0–1。这些数值**全部是我按常识构造的**，
没有任何测绘或公开资料来源。初版还配了"十八盘""南天门"这类真实地名，等于把虚构坡度和真实地点绑在一起，
最容易被质疑。

**已处理**：文件改名加 `_synthetic`，真实地名全部去掉，每段 `note` 标了"（构造）"，另加 `data/README.md` 说明。

**仍待 A/C 决定**：如果能找到任一景区的真实高程与距离（公开资料即可），替换 `baseline`，合成剖面保留做敏感性对比；
"合成 vs 实测"的差异本身可以写成论文的一个结论。

### 3.2 成本场景 `parameters.yaml` 中 `cost_*` 与 `ticket_*`

8000 元/套、1.2 元/Wh、12%/年维护、3 元/次换电、3 年折旧、4 人次/台/日、300 天/年、40 元/次收入 —— 全是我按行业印象给的，没有报价单或客流数据。

这些在论文里必须写成"情景假设（低/中/高）"，且 C 不能把它们写进正文当事实。

---

## 4. 附录：36 条 assumption 全表

### 4.1 物理/生理（23 条，Q1、Q2）

| 参数 | 符号 | 值 | 区间 |
|---|---|---|---|
| `pandolf_terrain_eta` | eta_t | 1.1 – | 1.0–1.3 |
| `step_height_reference` | h_ref | 0.15 m | 0.1–0.2 |
| `step_penalty_coeff` | c_s | 0.3 – | 0.1–0.5 |
| `step_fraction_default` | f_s | 0.0 – | 0.0–1.0 |
| `p_assist_rated` | P_max | 200 W | 100–300 |
| `chi_metabolic_replacement` | chi | 1.8 J_met/J_mech | 1.2–3.0 |
| `max_saving_fraction` | s_max | 0.35 – | 0.2–0.45 |
| `alpha_grav` | alpha_g | 0.45 – | 0.25–0.65 |
| `kappa_load_transfer` | kappa | 0.65 – | 0.6–1.0 |
| `p_electronics_idle` | P_idle | 5 W | 3–8 |
| `eta_gait` | eta_g | 0.9 – | 0.7–1.0 |
| `battery_usable_fraction` | SoC_0 | 0.9 – | 0.85–0.95 |
| `battery_round_trip` | eta_b | 0.95 – | 0.93–0.97 |
| `fatigue_recovery` | c_r | 0.045 /min | 0.02–0.08 |
| `intensity_reference` | phi_ref | 6 W/kg | 4–8 |
| `fatigue_initial` | F_0 | 0.05 – | 0.0–0.15 |
| `beta_fatigue_energy` | beta_F | 0.45 – | 0.2–0.7 |
| `rest_recovery_efficiency` | r_rest | 1.0 – | 0.7–1.0 |
| `speed_nominal` | v_0 | 1.0 m/s | 0.8–1.4 |
| `speed_floor` | v_floor | 0.15 m/s | 0.05–0.3 |
| `trail_length` | S_total | 4000 m | 1500–6000 |
| `target_elevation` | H_target | 1023 m | 400–1600 |
| `dt_integration` | dt | 1 s | 0.1–2.0 |

### 4.2 风险（5 条，Q3）

| 参数 | 符号 | 值 | 区间 |
|---|---|---|---|
| `exo_torque_share` | s_tau | 0.4 – | 0.25–0.55 |
| `gait_phase_error` | delta_phi | 0.08 – | 0.02–0.2 |
| `gait_phase_reference` | d_ref | 0.1 – | 0.05–0.15 |
| `gait_impact_coeff` | c_g | 0.25 – | 0.1–0.5 |
| `random_seed` | seed | 20251202 | 固定 |

### 4.3 成本与经济（8 条，Q4）

| 参数 | 符号 | 值 | 区间 |
|---|---|---|---|
| `cost_exo_unit` | C_x | 8000 CNY | 5000–15000 |
| `cost_battery_per_wh` | C_b | 1.2 CNY/Wh | 0.8–1.5 |
| `cost_maintenance_ratio` | r_m | 0.12 /年 | 0.08–0.18 |
| `cost_labor_per_swap` | C_l | 3 CNY | 2–6 |
| `device_life_years` | T_life | 3 年 | 2–5 |
| `trips_per_device_day` | n_trip | 4 人次/台/日 | 2–6 |
| `operating_days` | N_day | 300 天/年 | 250–330 |
| `ticket_benefit_per_trip` | B_trip | 40 CNY | 30–60 |

### 4.4 决策变量（不是假设，Q4 要优化的）

`battery_mass`（1–4 kg）、`rest_trigger_fatigue`（0.4–0.8）、`rest_duration`（2–10 min）。
这三条我有意做成优化变量，A 若认为其中某个应固定，直接说。

---

## 5. 验收方式

A 只需在本文档上做三件事，顺序就是优先级：

1. **F5（力矩反标定）必须重做** —— 现在这条是循环论证，Q3 的主导风险结论建立在它上面。
2. **F1（台阶）与 F6（疲劳恢复）给出形式与系数** —— 这两条决定 Q1 的模型形态和 Q2 的答案。
3. 其余参数在「区间是否合理」上打个勾即可，B 用区间做敏感性，不给单点。

A 签字后，B 的执行顺序：改 `parameters.yaml` → 改 `reference_impl` 对应函数 → 重跑 → 结果从 `results/provisional/` 迁到 `results/` → 论文数值替换。
