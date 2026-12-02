# 山地景区助行外骨骼：性能评估与投放决策

英文题目：*Performance Evaluation and Deployment Decision of Assistive Exoskeletons in Mountain Scenic Areas*

三人团队 12/02—12/06 建模项目。本仓库同时承载**代码**、**参数主表**、**模型说明书**与**论文**。

---

## 现在能跑什么

```bash
python -m src.run_baseline              # 主流程：results/ 下全部表格与图（约 25 s）
python -m src.crosscheck                # 积分器交叉验证：RK4 vs scipy 自适应解（约 10 s）
python -m src.sensitivity               # Morris 全局敏感性（约 60 s，8 参数 × 8 轨迹）
python -m unittest discover -s tests -v # 31 项物理与数值检验
python -m pytest -q                     # 同一套测试的 pytest 入口
```

依赖：Python ≥ 3.10。**主流程**只用 `numpy` + `matplotlib` + `pyyaml`（刻意避开重依赖，换机器零障碍）；
`scipy`（交叉验证）、`SALib`（敏感性）、`pytest`（测试入口）为可选增强，缺失时对应模块会明确报错、测试自动跳过，不影响主流程。

---

## 目录

```
config/parameters.yaml     参数主表（唯一事实来源，62 条，含单位/类型/来源/区间）
config/scenarios.yaml      用户情景、助力模式、扫描网格
data/terrain_scenarios.csv 四条地形剖面（分段坡度 + 踢面高 + 台阶覆盖率）
src/units.py               单位与角度换算（坡度角↔坡度、代谢功率↔电功率）
src/config.py              参数与情景的带类型读取、@引用解析、主表导出
src/terrain.py             分段地形查询、累计高程、Tobler 步速上限、剖面校验
src/metabolism.py          Q1 代谢功率：ACSM / Pandolf / Minetti + 台阶 + 疲劳 + 助力
src/dynamics.py            Q2 RK4 积分 + 事件二分定位 + 疲劳/电量/高程/距离
src/risks.py               Q3 三类风险指标
src/control.py             Q4 助力策略（constant / slope_threshold / state_aware）
src/optimization.py        Q4 电池×策略联合与分层优化
src/economics.py           Q4 成本—效益、BCR、车队规模
src/crosscheck.py          scipy 自适应积分器对照（数值验证，写入 §9.3）
src/sensitivity.py         Morris 全局敏感性筛选（写入 §9.4）
src/plotting.py            论文用图（英文标注、300 dpi、色盲友好）
src/io_utils.py            随机种子、CSV/JSON 写出、运行日志
docs/model_spec.md         模型说明书 v0.1（接口冻结 + 方程 + 假设 + 缺口）
docs/figures/model_flow.svg 四问关系图（Figure 1 候选）
paper/main.md              论文骨架（英文，含已完成的正文段落）
paper/references.bib       文献库（10 条，核验状态见 checklist）
paper/figure_table_plan.md 图表编号与写作进度
results/                   所有输出（tables / figures / logs），可随时重建
```

---

## 三条铁律（与团队分工文件一致）

1. **单一事实来源**：任何数值只能在 `config/parameters.yaml` 里出现一次；代码里不许有魔法数字。
2. **公式变更留痕**：改公式必须同时改 `docs/model_spec.md` 第 11 节，并升级 `meta.version`。
3. **不编造**：没有外部数据就标 `type: assumption`，给区间，并做敏感性分析。

---

## 12/02 完成状态（接口与参数冻结 V1）

| 里程碑 | 状态 | 证据 |
|---|---|---|
| 四问输入输出、变量、单位、参数分类明确 | ✅ | `docs/model_spec.md` §1–§3 |
| 参数主表（给定/文献/假设/决策 四类分栏） | ✅ 62 条 | `config/parameters.yaml` → `results/tables/parameter_master.csv` |
| 地形分段数据结构与情景配置 | ✅ 4 条剖面 21 段 | `data/terrain_scenarios.csv` |
| 统一单位换算 | ✅ | `src/units.py` + 测试 |
| 随机种子、CSV 导出、绘图模板 | ✅ | `src/io_utils.py`, `src/plotting.py` |
| 第一问基础能耗公式候选与适用条件 | ✅ 三模型交叉核验 | `docs/model_spec.md` §4 |
| 缺失参数清单 | ✅ 8 项（O-1…O-8） | `docs/model_spec.md` §9 |
| 端到端骨架（Q1→Q2→Q3→Q4 成本预览） | ✅ 全链路可跑 | `python -m src.run_baseline` |
| 论文目录与英文标题层级 | ✅ | `paper/main.md` |
| 问题重述、问题分析、假设候选 | ✅ | `paper/main.md` §1–§3 |
| 图表清单 | ✅ 10 图 9 表 | `paper/figure_table_plan.md` |
| 文献库 | 🟡 10 条，7 条待核验 | `paper/literature_checklist.csv` |
| 数值验证：RK4 vs scipy 自适应解 | ✅ 时间差 <0.01 min，高程差 <0.01 m | `results/tables/q2_integrator_crosscheck.csv` |
| 全局敏感性（Morris 筛选） | ✅ 8 参数排名与 σ | `results/tables/q3_sensitivity_morris.csv` + `fig_sensitivity_morris.png` |

---

## 12/03 起要接的东西

* A：决定是否引入载荷效率因子 λ_L（开放项 O-1），若引入需重算 Q1 全部图；冻结 Q1 主模型。
* B：Q2 批量情景（游客/救援 × 4 条剖面 × 电池网格），断电后被动负重切换的回归测试。
* C：把 `paper/main.md` §5–§6 的占位数字替换为冻结版 CSV；补齐 R05–R07、R10 的卷期页码。

详细交接见 `docs/handoff_day1.md`。
