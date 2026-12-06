# 交给论文手（C）的材料清单

> 代码侧已完成：模型 v1.0全部实现、40 项校验通过、四问结果齐全。  
> 本文告诉你**能用什么、放在哪、怎么引用、不能写什么**。数字统一从 `results/provisional/tables/` 取



---

## 1. 可直接用的表（按论文节排）

| 论文位置             | 文件                                              | 内容                                  | 备注            |
| ---------------- | ----------------------------------------------- | ----------------------------------- | ------------- |
| §5.1 参数          | `parameter_master.csv`                          | 76 条参数的符号/值/区间/类型/来源                | 附录用，正文只引不贴全表  |
| §5.4 Q1 模型对比     | `q1_model_crosscheck.csv`                       | ACSM/Pandolf/Minetti 在 0–30° 的功率    | 正文 Table 1    |
| §5.4 Q1 参数扫描     | `q1_power_sweep.csv`                            | 坡度×步速×负重×台阶×三种模式，426 行              | 出图用，不整表贴      |
| §6.4 Q2 基准       | `q2_climb_summary.csv`                          | 两类人群的停止原因/用时/高程/耗电/代谢能量             | 正文 Table 2    |
| §6.4 电池权衡        | `q2_battery_sweep.csv`                          | 1–4 kg 的用时、高程、余电                    | 正文 Table 4 或图 |
| §9.3 数值验证        | `q2_integrator_crosscheck.csv`                  | RK4 vs scipy 两种剖面×三档步长              | 正文 Table（验证节） |
| §7 Q3 风险         | `q3_risk_baseline.csv`                          | R1/R2/R3 指标与合成分数                    | 正文 Table 3    |
| §7.3 Monte Carlo | `q3_monte_carlo_summary.json`                   | 三工况的 P(R1)/P(R2)/P(R3)、CI、主导风险      | 正文 Table 5    |
| §7.3 抽样明细        | `q3_monte_carlo_runs.csv`                       | 600 行逐次记录                           | 附录或支撑材料       |
| §9.4 敏感性         | `q3_sensitivity_morris.csv`                     | 10 参数 × 3 输出（H\*/耗电/峰值力矩）的 μ\*、σ、排名 | 正文 Table 6    |
| §8 Q4 优化         | `q4_joint_vs_hier_tourist.csv`、`..._rescue.csv` | 联合 vs 两个分层解                         | 正文 Table 7    |
| §8 Q4 全景         | `q4_grid_all.csv`                               | 84 个候选的目标与指标                        | 附录 / Pareto 图 |
| §8 成本            | `q4_summary.json`                               | 单次成本、BCR、50 台车队                     | 正文 Table 8    |
| 开篇               | `docs/figures/model_flow.svg`                   | 四问关系图                               | 论文 Figure 1   |

## 2. 可用的图（`results/provisional/figures/`，300 dpi，英文标注）

| 文件                            | 内容                     | 建议位置     |
| ----------------------------- | ---------------------- | -------- |
| `fig_q1_power_vs_slope.png`   | 左：三种模式功率；右：相对无设备的节能百分比 | Figure 2 |
| `fig_q1_sensitivity.png`      | 步速/负重/踢面高三联            | Figure 3 |
| `fig_q1_model_crosscheck.png` | 三模型交叉核验                | Figure 4 |
| `fig_q2_trajectories.png`     | 高程/疲劳/电量三面板            | Figure 5 |
| `fig_q2_battery_sweep.png`    | 电池质量 vs 时长/余电          | Figure 6 |
| `fig_sensitivity_morris.png`  | 三输出 μ* 排名（含 CI）        | Figure 7 |
| `fig_q4_pareto.png`           | 电池×策略散点 + 联合最优星标       | Figure 8 |

缺的图（需要 A 确认要不要补）：风险雷达图、MC 概率柱状图、成本曲面。数据都已具备。

---

## 3. 可以写进正文的定量结论（每条附来源）

1. **单位自洽**：3.5 ml/kg/min × 20.1 J/ml ÷ 60 = 1.17 ≈ 题目 1.2 W/kg。
2. **三模型一致区间**：0–20° 互差 < 8%；30° 处 ACSM 比 Minetti 低约 16%（`q1_model_crosscheck.csv`）→ 陡坡结论给区间。
3. **Q2 基准**：观光 189.6 min 登顶、耗电 88.0 Wh、末态疲劳 0.59；救援 204.6 min、115.3 Wh、0.52（`q2_climb_summary.csv`）。
4. **休息是机制而非设定**：不休息只到 560.8 m（76.3 min），休息后 1023 m，差 1.8 倍。
5. **Q3 风险结构**：观光峰值膝力矩 69.3 N·m（0.58× 阈值）；救援 96.2 N·m（0.80×）；救援的 MC 力矩超载概率 10.5% [7.0%, 15.5%]（`q3_monte_carlo_summary.json`）。
6. **敏感性主导参数不重叠**：H* 由 c_r（μ\*=784 m）主导；耗电由 α_g（138 Wh）主导；力矩由 k₁（24.4 N·m）与 s_τ 主导 → 多目标优化的理由（`q3_sensitivity_morris.csv`）。
7. **电池规格非线性**：1 kg 与 2 kg 都能登顶，但余量 66.6 vs 219.8 Wh。
8. **数值可信**：RK4 与 scipy 对拍 Δt ≤0.12 s、ΔH ≤0.005 m。
9. **联合 vs 分层差额为 0**（本网格下），原因是目标在电池维度单调、风险项事件门控、网格较粗（`q4_joint_vs_hier_*.csv`）。

---

## 4. 不能这样写（会被扣分或质疑）

| 不要写                        | 原因                                                          |
| -------------------------- | ----------------------------------------------------------- |
| "实测地形" / "某景区实测坡度"         | 地形是构造的（`data/terrain_scenarios_synthetic.csv`），只能写"构造的合成剖面" |
| "市场价格" / "采购价 8000 元"      | 全部是 `assumption`，必须写"情景假设（低/中/高），非市场报价"                     |
| "P(R2)=63% 说明设备有 63% 概率失配" | 该概率主要由 δ 的均匀假设决定，应写成"在 δ~U(0.02,0.20) 的假设下"                 |
| "断电风险显著"                   | 本参数下 R1 恒为 0（1–4 kg 全登顶），只能作为低概率高后果讨论                       |
| 任何"k_τ=3.2"或"c_g=0.25"     | 这两个系数已按 A 定案删除（循环论证 / 无锚点）                                  |
| 未复核的数值当最终结论                | 数字在 `results/provisional/`，A 复核前请标注"待复核"或直接用文中给的区间表述        |

---

## 5. 参考文献状态

`paper/references.bib` 共 23 条：

- **已核验含 DOI（12 条）**：Pandolf 1977、Minetti 2002、Sawicki 2020、Luo 2024、Costigan 2002、膝力矩综述 2020、Kao 2023、Carroll 2017、Sahlin 1989、Minetti 2020 楼梯预印本、Strutzenberger 2017、ACSM 方程 2013。
- **电池衰减（2 条）**：Cheng 2017、低温老化 2026。
- **沿用原库（9 条）**：ACSM 指南、Collins 2015、Sawicki 2008、Mooney 2014、Ding 2016、Ishmael 2021、Winter 2009、Tobler 1993。

引用时优先用带 DOI 的那 12 条支撑参数；其余作背景引用。**不要新增未核验条目**。

