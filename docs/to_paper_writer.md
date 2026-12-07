# 交给论文手（C）的材料清单 · v1.2

> 代码侧状态：按《A类问题执行定案 V1》（2026-12-07）完成 A1–A8 的代码落地，44 项校验通过。
> 数字口径统一从 `results/provisional/tables/` 取。**A 复核数值前仍标"待复核"。**

---

## 1. 可直接用的表

| 论文位置 | 文件 | 内容 | 备注 |
|---|---|---|---|
| §5.1 参数 | `parameter_master.csv` | **80 条**参数（符号/值/区间/类型/来源） | 附录；正文只引不贴全表 |
| §5.4 Q1 模型对比 | `q1_model_crosscheck.csv` | ACSM/Pandolf/Minetti 0–30° | 正文 Table 1 |
| §5.4 Q1 扫描 | `q1_power_sweep.csv` | 坡度×步速×负重×台阶×三模式 | 出图用，不整表贴 |
| §6.4 Q2 基准 | `q2_climb_summary.csv` | 停止原因/用时/高程/耗电/代谢 | 正文 Table 2 |
| §6.4 电池权衡 | `q2_battery_sweep.csv` | 1–4 kg 用时/高程/余电 | 正文 Table 4 或图 |
| §4.4 F0 敏感性 | `q2_f0_sweep.csv` | F0=0/0.05/0.15 × 两场景 | 正文小表（A8 要求） |
| §4.2 T_max 敏感性 | `q2_tmax_sweep.csv` | T_max=4/6/8/10/12 h | 正文小表（A6 要求） |
| §9.3 数值验证 | `q2_integrator_crosscheck.csv` | RK4 vs scipy，两剖面×三档步长 | 验证节 |
| §5.3 Q3 风险 | `q3_risk_baseline.csv` | R1/R2/R3 + 失配功率/能量 + 合成分 | 正文 Table 3 |
| §5.3 R1 边界 | `q3_r1_energy_boundary.csv` | 1–4 kg 的行程能量倍数 | 正文小表 |
| §5.3 R2 曲线 | `q3_r2_threshold_curve.csv` | δ_crit 0.04–0.20 的失配概率 | 正文图或小表 |
| §5.4 c_imp 敏感性 | `q3_cimp_sensitivity.csv` | δ∈{0.11,0.13,0.16} × c_imp∈{0.2…0.8}，15 组 | 正文小表（A4 要求"必做敏感性"） |
| §5.3 Monte Carlo | `q3_monte_carlo_summary.json` | 三工况 P(R1)/P(R2)/P(R3)、CI、主导风险 | 正文 Table 5 |
| §5.3 抽样明细 | `q3_monte_carlo_runs.csv` | 600 行逐次记录 | 附录 |
| §9.4 敏感性 | `q3_sensitivity_morris.csv` | 10 参数 × 3 输出的 μ*、σ、排名 | 正文 Table 6 |
| §6 Q4 优化 | `q4_joint_vs_hier_tourist.csv`、`..._rescue.csv` | 联合 vs 两个分层解 | 正文 Table 7 |
| §6 Q4 全景 | `q4_grid_all.csv` | 84 候选（含 `metabolic_relief_kj`） | 附录 / Pareto 图 |
| §6 Q4 成本 | `q4_summary.json` | 单次成本、BCR、50 台车队 | 正文 Table 8 |
| 开篇 | `docs/figures/model_flow.svg` | 四问关系图 | Figure 1 |

## 2. 可用的图（`results/provisional/figures/`，300 dpi，英文标注）

| 文件 | 内容 | 建议位置 |
|---|---|---|
| `fig_q1_power_vs_slope.png` | 左：三模式功率；右：相对节能百分比 | Figure 2 |
| `fig_q1_sensitivity.png` | 步速/负重/踢面高三联 | Figure 3 |
| `fig_q1_model_crosscheck.png` | 三模型交叉核验 | Figure 4 |
| `fig_q2_trajectories.png` | 高程/疲劳/电量三面板 | Figure 5 |
| `fig_q2_battery_sweep.png` | 电池质量 vs 时长/余电 | Figure 6 |
| `fig_sensitivity_morris.png` | 三输出 μ* 排名 | Figure 7 |
| `fig_q4_pareto.png` | 电池×策略散点 + 联合最优星标 | Figure 8 |

缺：风险雷达图、MC 柱状图、成本曲面（数据齐，随时可出）。

---

## 3. 必须改的正文（对应 A 定案 §4）

| # | 论文位置 | 改成什么 | 依据 |
|---|---|---|---|
| A1 | §6.2 Eq.(21)、§6.4、摘要、§9 | 目标函数加 `+ wB·ΔE_met/B_ref`（wB=0.20、B_ref=5000 kJ）；§6.4 的"省电换体力"改为"能耗—体能收益权衡" | `optimization.objective`、`q4_grid_all.csv` 的 `metabolic_relief_kj` |
| A2 | §6.1、§8.2、§6.5 | "guard applies min(u, u_need)" → "**guard raises u to at least u_need**"；删"would not raise"；§6.5 说明陡坡段 `u≥u_need` 且 `τ≤120` 有保障 | `control.with_torque_limit`、`risks.torque_limit_assist` |
| A3 | §5.1 Eq.(15)、§5.3 | `s₃ = clip((R3−0.8)/0.7, 0, 1)`；R_comp 结论更新（不再恒 0） | `risks.weighted_components` |
| A4 | §5.1 Eq.(13)、§5.3、§5.4 | R2 补 `ΔP_mis` 能量项，写明 δ 进入动力学；`c_imp=0.5` 标"无文献、assumption、必做敏感性" | `metabolism.power_breakdown`、`q3_risk_baseline.csv` 两列 |
| A5 | 摘要、§2.3、§5.3、§5.4、§9 | **最大文字改动**：删"widen to 0.02–0.20"；P(R2) 与主导风险整段重写——**游客 R2、救援 R3** | `q3_monte_carlo_summary.json` |
| A6 | §4.2 Eq.(11)、§4.4、§7 | 8h → `T_max`，"运营窗口假设，非生理停止"；2405 m 标"8h 窗口内"；§7 加 T_max 敏感性（4–12 h 全不触发） | `q2_tmax_sweep.csv` |
| A7 | §6.2、§6.5、§7 | 候选表更新为 **12 策略 × 7 电池 = 84**；推荐律同步 | `run_q4.POLICY_GRID` |
| A8 | §4.4、§7、§8.2 | H* 标"在 F0=0.05 下"；§8.2 的 "not varied" 改 "varied over {0, 0.05, 0.15}" | `q2_f0_sweep.csv` |

---

## 4. 可以写进正文的定量结论

1. **单位自洽**：3.5 ml/kg/min × 20.1 J/ml ÷ 60 = 1.17 ≈ 题目 1.2 W/kg。
2. **模型一致区间**：0–20° 互差 < 8%；30° 处 ACSM 比 Minetti 低约 16%。
3. **Q2 基准**：观光 189.6 min、耗电 88.0 Wh、末态疲劳 0.59；救援 204.6 min、115.3 Wh、0.52。
4. **休息是机制**：不休息只到 **544.6 m / 73.9 min**，休息后 1023 m，差 1.88 倍。
5. **Q3 确定性**：峰值膝力矩观光 69.3 N·m（0.577×）、救援 96.2 N·m（0.801×）；合成分 0 / 0.0008。
6. **Q3 概率**：P(R2)=0.205（解析 0.167）；P(R3)=0（观光）/ 0.005（救援）；**主导风险 游客 R2、救援 R3**。
7. **失配能量**：平均 ΔP_mis 0.69 kJ（观光）/ 0.95 kJ（救援）——相对 5411/7370 kJ 的全程代谢，占比 <0.02%。
8. **Q4 最优**：观光 J=0.6675（1.0 kg，θ_on=6°，u_max=0.30）；救援 J=0.6468（1.0 kg，θ_on=8°，u_max=0.90）。
   注意观光最优解的代谢是**净增加 127.9 kJ**（几乎不助力），详见 §6 第 1 条。
9. **联合 vs 分层**：两种顺序、两种默认策略下差额**全为 0**；原因是各电池质量下最优策略相同、目标随质量单调 → 两维度解耦。
10. **T_max 不触发**：4–12 h 全部 189.6 min 登顶，说明 8 h 不是本题的约束，只是运营口径。
11. **F0 只买时间**：F0 0→0.15 让观光多用 5 min、救援多用 10 min，高程不变（被山顶截断）。
12. **数值可信**：RK4 与 scipy 对拍 Δt ≤0.12 s、ΔH ≤0.005 m。
13. **失配代价是二阶效应**：最不利组合（c_imp=0.8、δ=0.16）只增加 61.6 kJ（全程 5360 kJ 的 **1.15%**）
    和 5 分钟；基准附近（c_imp=0.5、δ=0.13）只 19.2 kJ（0.36%）。结论：该系数无文献依据，
    但在合理区间内不改变登顶判断（`q3_cimp_sensitivity.csv`）。

---

## 5. 不能这样写（会被扣分或质疑）

| 不要写 | 原因 |
|---|---|
| "实测地形" | 地形是构造的（`terrain_scenarios_synthetic.csv`），写"构造的合成剖面" |
| "市场价格 / 采购价 8000 元" | 全是 `assumption`，写"情景假设（低/中/高），非市场报价" |
| "P(R2)=20.5% 说明设备有 20.5% 概率失配" | 它是 δ~U(0.05,0.11) 假设下的 `P(δ>0.10)`，写"反映相位误差的不确定性" |
| "断电风险显著" | 1–4 kg 全登顶，R1 恒 0；只能写"选型边界"（1 kg 支持 1.34–1.76× 行程能量） |
| "救援力矩风险几乎为零" | P(R3)=0.5% 是**守卫饱和率**（满助力仍压不住），不是"没有风险" |
| "J 最优即对使用者最好" | 观光 J 最优 `u_max=0.30` 几乎不助力，代谢比不设备时**高 128 kJ**。见 §6 第 1 条 |
| 任何 "k_τ=3.2" / "c_g=0.25" | 已按 A 定案删除 |

---

## 6. 两条要 A 拍板的新问题（代码已按定案实现，但结论需要他确认口径）

1. **体能收益项权重太小，最优点偏向"少用电"。**
   `wB=0.20`、`B_ref=5000 kJ` 使收益项最多只有 `0.20×ΔE/5000`：救援 ΔE=163 kJ → 贡献 0.0065；
   观光 ΔE=**−128 kJ** → 贡献 −0.005。而成本项（≈0.15）与耗电项（≈0.03）大一个量级，
   于是观光最优点选了 `u_max=0.30`——**背着 3.6 kg 硬件却几乎不借力，代谢反而上升 2.4%**。
   → 要么调大 `wB`（如 1.0）或调小 `B_ref`（如 2000，即"每 2000 kJ 省 1 单位收益"），要么在论文里
   明确写"J 是运营侧目标，不等于使用者体验最优"。**这条建议 A 先看数再定，我不擅自改权重。**
2. **A2 修好后 R3 概率从 10.5% 掉到 0.5%，含义要重新解释。**
   守卫会把助力抬到 `u_need`，所以"超限"只发生在满助力仍不够的抽样里。这 0.5% 是**守卫饱和率**。
   论文若沿用"10.5% 力矩超载"就与代码矛盾；若写"0.5%"又不解释会显得风险被抹平。

---

## 7. 参考文献状态

`paper/references.bib` 共 21 条。**误标的 "ACSM 方程 2013" 已删除**：该 DOI（J Appl Physiol 114(9):1125-1131）
实为 Browning et al. 2013，不是 ACSM 方程；引用 ACSM 请用 `acsm2018`。

- 已核验含 DOI（11 条）：Pandolf 1977、Minetti 2002、Sawicki 2020、Luo 2024、Costigan 2002、
  膝力矩综述 2020、Kao 2023、Carroll 2017、Sahlin 1989、Minetti 2020 楼梯、Strutzenberger 2017。
- 电池（2 条）：Cheng 2017、低温老化 2026。
- 背景（9 条）：ACSM 指南、Collins 2015、Sawicki 2008、Mooney 2014、Ding 2016、Ishmael 2021、Winter 2009、Tobler 1993。

引用时优先用带 DOI 的条目支撑参数；**不要新增未核验条目**。
