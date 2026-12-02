# 图表清单（Figure & Table Plan）

> 论文正文按此编号引用。`来源` 必须是 `results/` 下的冻结文件，禁止从草稿截图取数。
> 状态：✅ 已生成（骨架版数值） / 🟡 待正式运行 / ⬜ 未开始

## Figures

| ID | 文件名 | 内容 | 用到的问题 | 状态 | 备注 |
|---|---|---|---|---|---|
| F1 | `results/provisional/figures/fig_q1_power_vs_slope.png` | 代谢功率 vs 坡度，无设备/助力/断电被动三种模式 | Q1 | ✅ | 65 kg, 2 kg, 1.0 m/s；论文 §5.4 |
| F2 | `results/provisional/figures/fig_q1_sensitivity.png` | 三联图：步速、负重、踢面高对代谢功率的影响 | Q1 | ✅ | 每格都对比无/有助力 |
| F3 | `results/provisional/figures/fig_q1_model_crosscheck.png` | ACSM / Pandolf / Minetti 三模型交叉核验 | Q1 | ✅ | 20° 以内互差 <8%，30° 分叉 |
| F4 | `results/provisional/figures/fig_q2_trajectories.png` | 高程、疲劳、电量随时间的演化（两类人群） | Q2 | ✅ | 标注首个停止事件 |
| F5 | `results/provisional/figures/fig_q2_battery_sweep.png` | 电池质量 vs 登顶时长、末态电量 | Q2/Q4 | ✅ | 1 kg 边际、1.5 kg 起充裕 |
| F6 | `results/provisional/figures/fig_sensitivity_morris.png` | Morris 筛选：H* 与耗电量对 8 个参数的 μ* 排名（含置信区间） | Q2/Q3/Q4 | ✅ | 论文 §9.4；剖面延长 3× 避免截断 |
| F7 | `results/provisional/figures/fig_q3_risk_profile.png` | 三类风险指标在两类人群下的对比（雷达图或分组柱状） | Q3 | ⬜ | 12/04 出图；数据来自 `q3_risk_baseline.csv` |
| F8 | `results/provisional/figures/fig_q3_monte_carlo.png` | 风险概率分布（直方图/累积分布） | Q3 | ⬜ | 12/05 |
| F9 | `results/provisional/figures/fig_q4_pareto.png` | 电池质量—助力策略的 Pareto 前沿，标注联合/分层最优点 | Q4 | ⬜ | 12/05 |
| F10 | `results/provisional/figures/fig_q4_cost_surface.png` | 成本—效益曲面或 BCR 等高线（低/中/高情景） | Q4 | ⬜ | 12/05 |
| F11 | `docs/figures/model_flow.svg` | 四问模型关系图（论文 Figure 1） | 全局 | ✅ | 论文 §1.3 |

## Tables

| ID | 数据文件 | 内容 | 用到的问题 | 状态 |
|---|---|---|---|---|
| T1 | `results/provisional/tables/q1_model_crosscheck.csv` | 三模型在 0–30° 的功率对比与互差 | Q1 | ✅ |
| T2 | `results/provisional/tables/q2_climb_summary.csv` | 两类人群的停止原因、时间、最大高程、末态疲劳、剩余电量 | Q2 | ✅ |
| T3 | `results/provisional/tables/q3_risk_baseline.csv` | 三类风险指标与主导风险判定 | Q3 | ✅ |
| T4 | `results/provisional/tables/q2_battery_sweep.csv` | 电池质量网格：时长、高程、停止原因、末态电量 | Q2/Q4 | ✅ |
| T5 | ⬜ | Monte Carlo 风险概率与置信区间 | Q3 | ⬜ |
| T6 | ⬜ | 联合优化 vs 分层优化：目标值、电池规格、策略参数、差距 | Q4 | ⬜ |
| T7 | ⬜ | 成本情景表（低/中/高）：单次成本、BCR、回收期、投放规模 | Q4 | ⬜ |
| T10 | `results/provisional/tables/q2_integrator_crosscheck.csv` | RK4 与 scipy 自适应解在两种剖面、三种步长下的时间/高程偏差 | Q2/§9.3 | ✅ |
| T11 | `results/provisional/tables/q3_sensitivity_morris.csv` | Morris μ、μ*、σ、置信区间及排名 | §9.4 | ✅ |
| T8 | `results/provisional/tables/parameter_master.csv` | 参数主表（67 条，含单位/类型/来源/区间） | 附录 A | ✅ |
| T9 | `results/provisional/tables/terrain_segments.csv` | 四条地形剖面的分段表与累计高程 | 附录 B | ✅ |

## 写作进度

| 章节 | 负责人 | 状态 | 备注 |
|---|---|---|---|
| Abstract | C | 🟡 骨架 + 占位 | 数值需在 12/05 后统一替换 |
| 1 Introduction | C | 🟡 重述完成，需自查是否照抄题面 | |
| 2 Problem Analysis | C | ✅ 初稿 | 每问「为何此法」已写 |
| 3 Assumptions | C | ✅ 12 条，与 `docs/model_spec.md` A-01…A-12 对齐 | |
| 4 Notation | C | ✅ 与参数主表符号一致 | |
| 5 Q1 Model | C | 🟡 公式与图表已到位，讨论待补文献数字 | |
| 6 Q2 Model | C | 🟡 同上 | |
| 7 Q3 Risk | C | ⬜ 等 12/04 风险表冻结 | |
| 8 Q4 Optimisation | C | ⬜ 等 12/05 优化结果 | |
| 9 Validation | C | 🟡 已有 7 项自动检验 + 积分器交叉验证 + Morris 筛选，Sobol 待补 | |
| 10 Evaluation | C | 🟡 初稿 | |
| References | C | 🟡 10 条已录，7 条待核验 | |
| AI Statement | C | ⬜ 12/06 | 不计入 25 页 |
