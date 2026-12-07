# 山地景区助行外骨骼：性能评估与投放决策

> **状态：模型 v1.2 —— 在 A 的 v1.0 签字版之上，按《A类问题执行定案 V1》（2026-12-07）落地 A1–A8。**
> 新增 c_imp 相位失配项（A4）、扭矩守卫改下限语义（A2）、R3 连续 margin 罚（A3）、
> 目标加体能收益项（A1）、T_max 参数化与扫描（A6）、策略网格 12 个（A7）、F0 扫描（A8）、
> δ 区间回到 [0.05,0.11]（A5）。
> 数值仍在 `results/provisional/`（按交接说明 §0.4：A 未复核数值前不进论文）。
> 代码说明书：[`docs/code_manual.md`](docs/code_manual.md)；给论文手的材料清单：[`docs/to_paper_writer.md`](docs/to_paper_writer.md)。

英文题目：*Performance Evaluation and Deployment Decision of Assistive Exoskeletons in Mountain Scenic Areas*

三人团队 12/02—12/06 建模项目。本仓库同时承载**代码**、**参数主表**、**模型说明书**与**论文**。

代码里不写注释、不写文档字符串（团队约定），**本文件第 3 节是全部函数的说明书**。建模公式与实现口径见 `docs/model_spec.md`（v1.2）。

---

## 1. 现在能跑什么

```bash
python -m src.reference_impl.run_baseline     # Q1-Q3 + F0 扫描 + 成本预览 → results/provisional/（约 30 s）
python -m src.reference_impl.run_q4           # Q4 联合 vs 分层（84 候选，含无设备对照仿真）（约 5 min）
python -m src.reference_impl.run_boundary      # R1 能量边界、R2 阈值曲线、分层差额、T_max 扫描（约 7 min）
python -m src.reference_impl.monte_carlo      # Q3 风险概率（3 工况 × 200 次，固定种子）（约 7 min）
python -m src.reference_impl.sensitivity      # Morris 全局敏感性（10 参数 × 3 输出）（约 4 min）
python -m src.reference_impl.crosscheck       # 积分器对拍：RK4 vs scipy 自适应解（约 10 s）
python -m pytest -q                           # 44 项校验（全部通过）
```

依赖分层：**主流程**只需 `numpy` + `matplotlib` + `pyyaml`（刻意避开重依赖，换机器零障碍）；
`scipy`（交叉验证）、`SALib`（敏感性）、`pytest`（测试入口）为可选增强，缺失时对应模块明确报错、相关测试自动跳过，不影响主流程。

---

## 2. 目录

```
config/parameters.yaml     参数主表（唯一事实来源，80 条，六类分栏，含单位/来源/区间）
config/scenarios.yaml      用户情景、助力模式、扫描网格
data/terrain_scenarios_synthetic.csv 四条地形剖面（分段坡度 + 踢面高 + 台阶覆盖率）
docs/code_manual.md        代码说明书（模块功能、接口、结论、复现方式）
docs/to_paper_writer.md    交给论文手的材料清单与数值边界
docs/pending_decisions.md  12/02 的待签清单（已由 A 的交接说明全部关闭，留作历史）
docs/model_spec.md         模型说明书 v1.2（A 定案公式 ↔ 代码位置 ↔ 校验清单）
docs/handoff_day1.md       12/02 交接单
docs/figures/model_flow.svg 四问关系图（论文 Figure 1）
paper/main.md              论文骨架（英文，§5–§8 已写出可用的正文）
paper/references.bib       文献库（23 条，A 部分含 DOI，核验状态见 checklist）
paper/figure_table_plan.md 图表编号与写作进度
src/                       脚手架（units / config / terrain / io_utils / plotting）+ reference_impl/
src/reference_impl/        参考实现：物理模型与三个驱动脚本（待 A 签字，见其 README）
tests/test_scaffold.py     脚手架检验（单位、配置、地形）
tests/test_reference_impl.py 参考实现检验（能耗、动力学、积分器一致性）
results/provisional/       参考实现的输出，**占位，不得引用**
```

---

## 3. 函数说明书

### 3.0 参数主表的字段约定（`config/parameters.yaml`）

每条参数是一条记录，字段含义：

| 字段 | 含义 |
|---|---|
| `id` | 代码里引用的唯一键，`p("id")` 取数值 |
| `symbol` | 论文符号，与 `docs/model_spec.md` 符号表一致 |
| `name_cn` | 中文名，写论文表格用 |
| `value` | 基准值。**这是全项目唯一允许出现数值的地方** |
| `unit` | 单位字符串，必须与 `src/units.py` 的口径一致 |
| `type` | `given`（题目给定）/ `literature`（文献可查）/ `assumption`（团队假设，必须给区间）/ `decision`（Q4 优化变量） |
| `source` | 出处或假设理由；`assumption` 必须写清为什么这么取 |
| `range` | 合理区间，敏感性分析与 Monte Carlo 的抽样边界 |
| `used_in` | 该参数被哪几问使用，`p.subset("Q2")` 靠它筛 |

单位口径：长度 m、质量 kg、时间 s（疲劳系数按 min）、功率 W、能量 Wh、力矩 N·m、角度 deg。
坡度统一以**角度**输入，代码内部按需转 `G=tanθ`（ACSM 要小数）或 `100G`（Pandolf 要百分数）。
`P_met`（人体代谢功率）、`P_mech`（关节机械助力）、`P_elec`（电池电功率）三者永不混用。

`config/scenarios.yaml` 里写 `"@参数id"` 表示引用主表的数值，加载时解析；数值字段也可以直接写常数（例如救援步速 0.95 m/s 是按负重下调的，不是主表参数）。

### 3.1 `src/units.py` — 单位与角度

全项目只有这里允许做单位换算，其它模块禁止自己乘除 60 或 3600。

| 函数 | 输入 → 输出 | 作用 |
|---|---|---|
| `deg2rad(θ_deg)` | 度 → 弧度 | 三角函数的统一入口 |
| `grade_from_deg(θ_deg)` | 坡度角 → 坡度 `tanθ`（小数） | ACSM 公式要的是小数坡度，不是百分数 |
| `percent_from_deg(θ_deg)` | 坡度角 → 百分坡度 | Pandolf 公式要的是百分数 |
| `min2s` / `s2min` | 分钟 ↔ 秒 | 疲劳系数按分钟给，积分按秒走 |
| `w_to_wh_per_s(P)` | W → Wh/s | 电池方程用，`P/3600` |
| `wh_to_j(E)` | Wh → J | 能量对账 |
| `vo2_to_power(VO2, e_O2=20.1)` | ml/min → W | `VO2·20.1/60` |
| `power_per_kg(P, m)` | W, kg → W/kg | 强度归一化，质量为 0 时抛错 |
| `vertical_speed(v, θ)` | m/s, 度 → m/s | 沿坡速度的垂直分量 `v·sinθ` |
| `horizontal_speed(v, θ)` | 同上 | 水平分量 `v·cosθ` |
| `path_speed_from_vertical(v_vert, θ)` | 垂直速度 → 沿坡速度 | 平地上抛错 |

### 3.2 `src/config.py` — 参数与情景读取

| 对象 | 说明 |
|---|---|
| `Params` | 参数主表的只读视图。`p("m_body_tourist")` 直接给数值；`p.range(id)` 给区间；`p.record(id)` 给整条元数据；`p.export_csv(path)` 导出成论文附录表 |
| `Params.subset("Q2")` | 取 `used_in` 含该问题的参数子集，方便按问题查表 |
| `load_params(path)` | 读 `config/parameters.yaml` → `Params`；参数 id 不存在时抛 `KeyError`，不返回缺省值 |
| `load_scenarios(params, path)` | 读 `config/scenarios.yaml`，把 `"@参数id"` 解析成数值 |
| `_resolve_refs(obj, params)` | 上面那步的递归实现 |
| `Config` | 一次性拿到 `params` 和 `scenarios`；`cfg["user_scenarios"]["tourist"]`；`cfg.version` 给参数版本号 |

### 3.3 `src/terrain.py` — 地形

| 对象 | 说明 |
|---|---|
| `Segment` | 一个路段：`s_start`、`length`、`slope_deg`、`step_height`、`step_fraction`、`surface`。属性 `s_end`、`grade`、`elevation_gain`、`effective_step_height` |
| `TerrainProfile.from_csv(profile_id)` | 从 `data/terrain_scenarios_synthetic.csv` 读某条剖面 |
| `profile.at(s)` | 位置 `s` 处的路段；两端自动钳制 |
| `profile.elevation_at(s)` | 从起点到 `s` 的累计爬升（解析积分，不靠逐段累加的误差） |
| `profile.position_of_elevation(h)` | 上式的反函数，剖面爬不到该高程时返回 `None` |
| `profile.total_length` / `.total_gain` | 总长、总爬升 |
| `profile.segments_above(s)` | 尚未走完的路段 |
| `profile.validate()` | 返回警告列表（断点、负长度、非法坡度、台阶踏面不合理）。空列表=干净 |
| `profile.to_rows()` | 展平成表格行，直接写 CSV |
| `available_profiles()` | 列出 CSV 里所有剖面 id |
| `tobler_speed_mps(θ, v_T=6, k_T=3.5)` | Tobler 徒步速度上限 `6·exp(−3.5|G+0.05|)/3.6`，用作步速的物理天花板 |
| `repeat_profile(profile, times=3)` | 首尾相接复制若干遍。用于求「可持续攀登极限」——短剖面会让 `H_max` 卡在山顶 |

### 3.4 `src/metabolism.py` — Q1 代谢功率

| 函数 | 说明 |
|---|---|
| `default_params()` | 惰性加载参数表单例，避免每次调用都读 YAML |
| `device_mass_carried(m_b, p, carrying)` | 设备折算成「实际被人背着」的质量 `κ(m_x+m_b)`；断电后仍要算 |
| `effective_grade(θ, h_s, f_s, p)` | 台阶把坡度放大：`G·(1+c_s·h_s·f_s/h_ref)`。只放大坡度项，避免重复计算垂直做功 |
| `_acsm` / `_pandolf` / `_minetti` | 三个基础模型的内部实现，都返回 `(总代谢功率, 静息份额)`；静息份额用于让疲劳只放大运动项 |
| `power_breakdown(...)` | **核心函数**。给定体重、负重、步速、坡度、疲劳、助力档位、台阶、电池质量，返回 dict：`P_met`（人体实际消耗）、`P_rest`、`P_loco`、`P_mech`（关节机械助力）、`P_elec`（电池电功率）、`P_save`（代谢节省）、`device_cost`、`net_gain`、`m_move`、`grade_eff` |
| `metabolic_power(...)` | 同上但只返回 `P_met`，Q2–Q4 的唯一入口 |
| `electrical_power(**kw)` | 同上但只返回 `P_elec` |
| `intensity(m_body, P_met, p)` | 归一化运动强度 `φ=(P_met/M)/φ_ref`，喂给疲劳方程 |

### 3.5 `src/dynamics.py` — Q2 动态攀登

| 对象 | 说明 |
|---|---|
| `constant_assist(u)` | 固定档位策略（基线对照） |
| `rule_based_assist(θ_on)` | 临时规则策略：只在真爬坡时出力，电量低时收力 |
| `ClimbResult` | 一次仿真的全部结果：`t, S, H, F, E, P_met, P_elec, v, theta, u, step_fraction, mode` 等长数组，加 `stop_reason, stop_time, max_elevation, battery_depleted_at, events, meta`。属性 `distance`、`energy_used_wh`、`metabolic_energy_kj`、`average_power`；方法 `summary()` 出单行指标、`to_csv(path)` 出轨迹表 |
| `simulate_climb(...)` | **核心函数**。RK4 固定步长积分 + 二分事件定位；支持疲劳触发休息、断电后切换被动负重；`stop_on_depletion=False` 时断电后继续爬（Q3 用这条轨迹打分）。返回 `ClimbResult` |
| 内部 `deriv` | 状态导数 `[dF, dE, dH, dS]`，休息态与行走态两套 |
| 内部 `locate` | 一步内二分定位事件时刻，40 次迭代 → 误差 <1e-6 s |

### 3.6 `src/risks.py` — Q3 风险

| 对象 | 说明 |
|---|---|
| `joint_torque(θ, M, L, u, f_s)` | 准静态峰值膝力矩 `k_τ(M+L)sinθ(1+0.3f_s)(1−s_τ·u)`，`k_τ` 由 1.4 N·m/kg 反标定 |
| `evaluate_risks(result, scenario, ...)` | 在一条轨迹上算三类风险：`r1_depleted`、`r1_energy_margin`（余量比）、`r1_passive_overload`、`r2_extra_power_w`、`r2_index`、`r3_peak_torque_nm`、`r3_exceedance`。返回 `RiskReport` |
| `composite_score(report, weights)` | 先把三个量纲不同的指标各自映射到 [0,1]，再按权重加权；禁止直接相加原始值 |
| `scenario_weights(scenario)` | 场景权重占位（救援偏 R₃，观光偏 R₁），12/04 用 AHP 替换 |
| `RiskReport.to_row()` | 转成表格行 |

### 3.7 `src/control.py` — Q4 助力策略

| 函数 | 说明 |
|---|---|
| `PolicyParams` | 策略旋钮：`theta_on`、`theta_full`、`u_max`、`fatigue_soft`、`soc_soft`、`u_min`，就是 Q4 的决策变量 |
| `constant(level)` | 恒定档位 |
| `slope_threshold(θ_on, u_max)` | 过阈值就满助力 |
| `state_aware(params)` | 主策略：坡度斜坡 × 疲劳降额 × 电量衰减。疲劳越深越收力（保护关节），电量越低越省电 |
| `make_policy(name, **kw)` | 工厂，`name ∈ {constant, slope_threshold, state_aware, mpc}`；`mpc` 属 P2，明确抛 `NotImplementedError` |
| `describe(params)` | 把策略参数摊成 dict，写日志用 |

### 3.8 `src/optimization.py` — Q4 优化

| 函数 | 说明 |
|---|---|
| `evaluate_candidate(...)` | 跑一次仿真，返回目标函数需要的指标：`reached, deficit_m, time_min, energy_used_wh, soc_end, metabolic_kj, stop_reason` |
| `grid_battery_only(...)` | 固定策略扫电池质量，Q3/Q4 基线图用 |
| `grid_joint(...)` | 电池 × 策略族的全交叉网格，返回 `Candidate` 列表 |
| `objective(metrics, weights)` | 标量化目标（越高越好）：登顶率 − 时间 − 能耗 − 质量惩罚，权重是 Q4 的政策选择 |
| `compare_joint_vs_hierarchical(...)` | 三种解法对比，待 12/05 实现 |

### 3.9 `src/economics.py` — Q4 成本效益

| 函数 | 说明 |
|---|---|
| `CostScenario` | 一套成本假设（低/中/高） |
| `scenarios_from_params(p)` | 用主表的值 + 低/高情景构造三套成本包 |
| `annual_cost(s, m_b, p)` | 单台年成本拆项：折旧 + 电池 + 维护 + 换电人工；并给单次服务成本与年服务人次 |
| `benefit_cost_ratio(cost, revenue, ...)` | BCR 与盈亏平衡人次。分子除租金外可加代谢收益/登顶率/风险下降，转换系数 λ 必须显式传入，不许藏常数 |
| `fleet(n, cost, benefit, investment)` | 放大到车队：年成本、年收益、年利润、回收期 |

### 3.10 `src/plotting.py` — 论文用图

全部英文标注、300 dpi、Okabe-Ito 色盲友好配色，均返回保存路径。

| 函数 | 图 |
|---|---|
| `q1_power_vs_slope(curves, title, delta)` | 左：三种模式的绝对代谢功率；右：相对无设备的节能百分比（只画绝对值时 5% 的差异看不出来） |
| `q1_sensitivity_panels(panels)` | 步速 / 负重 / 踢面高三联图 |
| `q1_model_crosscheck(series)` | ACSM vs Pandolf vs Minetti |
| `q2_trajectories(results)` | 高程、疲劳、电量三面板共用时间轴 |
| `q2_battery_sweep(rows)` | 电池质量 vs 时长 / 末态电量 |
| `_save(fig, name)` | 统一保存到 `results/provisional/figures/` |

### 3.11 `src/crosscheck.py` — 数值验证（需要 scipy）

| 函数 | 说明 |
|---|---|
| `climb_rhs_factory(...)` | 用公共 API 重建与 `dynamics` 完全相同的右端项和三个终止事件，供 `solve_ivp` 使用 |
| `scipy_climb(...)` | 自适应 RK45（rtol 1e-9）跑一次，返回停止原因、时间、最大高程 |
| `compare(terrain_id, dt, ...)` | 与自写 RK4 对比，返回时间偏差、高程偏差与步数 |
| `main()` | 两种剖面 × 三档步长，写 `q2_integrator_crosscheck.csv` |

### 3.12 `src/sensitivity.py` — 全局敏感性（需要 SALib）

| 函数 | 说明 |
|---|---|
| `FACTORS` | 被筛选的 8 个参数（参数 id ↔ 论文符号） |
| `_PatchedParams` | 在参数表之上临时覆盖若干 id 的只读代理，避免为跑一次敏感性去改主表 |
| `_scenario_outputs(...)` | 跑一次攀登，返回 `H_max` 与 `E_used` |
| `morris_screening(...)` | Morris 采样 + 分析，返回 μ、μ*、σ、置信区间与排名 |
| `tornado_figure(rows)` | 两个横向条形图（按 μ* 排序） |
| `main()` | 写 `q3_sensitivity_morris.csv` 与 `fig_sensitivity_morris.png` |

### 3.13 `src/io_utils.py` — 复现基础设施

| 函数/类 | 说明 |
|---|---|
| `ensure_dirs()` | 建 `results/{tables,figures,logs}` |
| `set_seed(seed)` | 返回独立 `Generator`，禁止用全局 `np.random` 状态 |
| `write_csv(rows, path)` | 带 BOM 写出（Excel 友好），空表直接报错 |
| `write_json(obj, path)` | 结果快照 |
| `git_revision()` / `environment()` | 记录版本与环境，写进日志 |
| `RunLog(name)` | 运行日志：`.info(msg)` 同时打印与落盘，`.close()` 收尾 |

### 3.14 `src/run_baseline.py` — 主流程

| 函数 | 说明 |
|---|---|
| `q1_sweep(cfg, log)` | 坡度 × 步速 × 负重 × 台阶 × 三种模式的扫描，写 `q1_power_sweep.csv` |
| `q1_crosscheck(cfg, log)` | 三模型对照表 |
| `q1_figures(cfg, log)` | 出 F1/F2/F3 三张图 |
| `q2_runs(cfg, log)` | 两类人群各跑两遍（正常停止 / 断电后继续），出 T2、T3、F4、F5 与电池扫描 |
| `q4_cost_preview(cfg, log)` | 经济模块自检（不是正式结论） |
| `main()` | 串起来：参数导出 → 地形表 → Q1 → Q2 → Q3 → Q4 预览 → summary.json |

### 3.15 `tests/`

| 文件 | 内容 | 归属 |
|---|---|---|
| `test_scaffold.py` | 单位换算、参数加载与 `@引用`、地形连续性与高程反演、Tobler 单调性（12 项） | B |
| `test_reference_impl.py` | 量纲自洽、功率单调性、边界退化、上界、能量不越界、步长稳定、同种子复现、与 scipy 独立解一致（19 项） | 参考实现 |

检验的是**物理与数值性质**而不是实现细节；A 改模型后，`test_reference_impl.py` 里的断言需同步复核。

### 3.16 `src/reference_impl/`

B 为了让接口跑通自己填的一套物理与决策逻辑，**A 未签字**。包内 `README.md` 说明每个模块的归属与转正流程；
待确认项见 `docs/pending_decisions.md`。它的存在只保证三件事：管道通、数值稳、接口冻结。

---

## 4. 几个必须知道的坑

都是开发时真实踩过、`CHANGELOG.md` 里有记录的：

| 坑 | 后果 | 正确做法 |
|---|---|---|
| `c_f = 0.008 /min` 当成每秒用 | 疲劳 7 分钟就爆表 | 积分前 `c_f·φ/60`，`c_r` 同理 |
| 助力功率写成恒定 `u·P_max` | 平地上也出力，物理上讲不通 | `u·min(P_max, α_g·P_grav)·η_g`，平地为 0 |
| 把 `P_elec` 当成人省下的功率 | 节能夸大 2–3 倍 | 人体只感受 `P_save`，电池只付 `P_elec`，差 `χ·η_m` 加待机 |
| `χ` 按「比例」取 0.55 | 助力收益被低估一个量级 | `χ` 是 J_met/J_mech，按肌肉效率应取 1.2–3.0 |
| Minetti 系数按 `i⁰…i⁵` 求值 | 0° 处算出 10.4 kW | 系数顺序是 `i⁵…i⁰`，代码里用 `g**(5-k)` |
| CSV 带 UTF-8 BOM | `DictReader` 读不到首列 | 读一律 `encoding="utf-8-sig"` |
| `H_max` 用短剖面 | 结果全卡在山顶，敏感性全为 0 | 用 `repeat_profile` 延长后再算 |
| `np.trapz` | numpy 2.x 已删除 | 用 `np.trapezoid` |
| 用 `import SALib` 判断可用性 | 它没有 `__version__`，会误判 | 试 `from SALib.sample import morris` |

---

## 5. 三条铁律（与团队分工文件一致）

1. **单一事实来源**：任何数值只能在 `config/parameters.yaml` 里出现一次；代码里不许有魔法数字。
2. **公式变更留痕**：改公式必须同时改 `docs/model_spec.md` 第 11 节，并升级 `meta.version`。
3. **不编造**：没有外部数据就标 `type: assumption`，给区间，并做敏感性分析。

---

## 6. 当前状态（2026-12-06）

| 项 | 状态 | 证据 |
|---|---|---|
| 模型口径与 A 签字版一致 | ✅ | `docs/model_spec.md` v1.0；`meta.version=1.0.0`、`frozen: true` |
| Q1 三种能耗模型 + 台阶/疲劳/助力 | ✅ | `metabolism.py` + 8 项校验 |
| Q2 四状态动力学 + 事件定位 | ✅ | `dynamics.py` + 6 项校验，含断开/休息回归 |
| Q3 三类风险 + 力矩重写 + R2 阈值事件 | ✅ | `risks.py` + 6 项校验 |
| Q4 策略/目标/联合 vs 分层/成本 | ✅ | `control.py`、`optimization.py`、`run_q4.py` |
| Monte Carlo 风险概率 | ✅ 3 工况 × 200 次 | `q3_monte_carlo_summary.json` |
| 全局敏感性 | ✅ 10 参数 × 3 输出 | `fig_sensitivity_morris.png` |
| 数值对拍（RK4 vs scipy） | ✅ Δt ≤0.12 s、ΔH ≤0.005 m | `q2_integrator_crosscheck.csv` |
| 自动校验 | ✅ 44 项全通过 | `pytest -q` |
| 参数主表 | ✅ 80 条，六类分栏 | `parameter_master.csv` |

待 A 回话的三点（影响论文写法）：R1 无量级、联合/分层差额为 0、P(R2) 由假设分布决定。详见 `docs/to_paper_writer.md` §6。

---

## 7. 交接

* 代码说明：`docs/code_manual.md`（模块功能、八个易错点、结果、局限）。
* 给论文手：`docs/to_paper_writer.md`（可用表图、可写结论、禁用表述、文献状态、待 A 拍板项）。

详细交接见 `docs/handoff_day1.md`。
