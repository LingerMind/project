# CHANGELOG

按团队规则，任何影响论文数值的改动都要在这里留一行，并写明「改了什么、为什么、影响哪些图」。

## [0.1.0-day1] — 2025-12-02

### 新增
- 项目骨架：`config/ data/ src/ tests/ results/ paper/ docs/`
- 参数主表 62 条（given 14 / literature 11 / assumption 36 / decision 5），全部带单位、来源、区间（当日傍晚增至 67 条）
- 地形剖面 4 条（baseline 4000 m / 1023 m 爬升；gentle；steep；stair_heavy）
- Q1 代谢功率：ACSM（主）+ Pandolf、Minetti（对照）+ 台阶修正 + 疲劳修正 + 外骨骼层
- Q2 动态攀登：RK4 + 二分事件定位 + 疲劳触发式休息 + 断电被动负重切换
- Q3 三类风险指标与合成评分
- Q4 助力策略工厂、电池网格、成本—效益
- 29 项单元测试（量纲、单调性、边界、上界、数值稳定、可复现、极端情形）
- 论文骨架（英文）、文献库、图表清单、模型说明书、四问关系图

### 修正（开发过程中发现并已解决的问题，写下来供论文「模型检验」引用）
1. **疲劳单位**：`c_f = 0.008 /min` 被误当作每秒使用，导致 7 min 即达疲劳上限。改为积分内除以 60。影响：Q2 全部时间尺度。
2. **助力功率恒定的不合理性**：原式 `P_mech = u·P_max` 使平地上也有助力。改为 `u·min(P_max, α_g·P_grav)`，只在有重力做功时出力，平地归零。影响：Q1 曲线形状、Q4 策略空间。
3. **χ 的量纲**：原按「比例」取 0.55，实为「每焦耳机械功可省多少焦耳代谢」，按肌肉效率 25–30% 应为 1.2–3.0，取 1.8。影响：Q1 助力收益从约 1% 修正到 4–7%，与文献可比。
4. **膝力矩系数**：`k_τ` 6.0 使游客在 26° 台阶即达 176 N·m（远超 120 阈值，风险失去区分度）。按「上台阶膝伸峰值 1.4 N·m/kg」反标定为 3.2。影响：Q3 主导风险判定。
5. **Minetti 系数顺序**：多项式系数按 `i⁵…i⁰` 存储，早期按 `i⁰…i⁵` 求值，0° 处得到 10.4 kW 的荒谬值。影响：F3 交叉核验图。
6. **CSV BOM**：`data/terrain_scenarios.csv` 带 UTF-8 BOM，`csv.DictReader` 读不到首列。统一用 `utf-8-sig` 读取，输出仍带 BOM（Excel 友好）。

## [0.1.1-day1] — 2025-12-02（晚）

### 新增
- 安装 scipy / pandas / pytest / SALib（国内源不通，走默认 PyPI；36 MB 轮子需 >180 s，故早前超时）
- `src/crosscheck.py`：用 `solve_ivp`(RK45, rtol=1e-9) 重解同一 RHS，与自写 RK4 对比
- `src/sensitivity.py`：SALib Morris 筛选，8 参数 × 8 轨迹，输出 μ*、σ 排名
- `src/terrain.repeat_profile`：剖面首尾相接延长，用于求解「可持续攀登极限」
- 测试 +2（延长剖面连续性、积分器一致性），共 31 项

### 关键结果
1. **积分器交叉验证**：RK4 与 scipy 自适应解的停止时间差 ≤0.002 min(0.12 s)、高程差 ≤0.005 m，
   步长 0.5/1/2 s 均如此 —— 论文 §9.3 可直接引用「结果不是积分格式的产物」。
2. **休息是登顶的必要条件**：关掉间歇休息后，游客在 76.3 min、560.8 m 处因疲劳上限停止；
   开启疲劳触发的 5 min 休息后登顶 1023 m。这条把「间歇恢复规律」从软约束变成结论性变量，
   Q4 应把休息策略一并优化（原计划只优化助力与电池）。
3. **Morris 筛选**（延长剖面 3×，避免 H* 被山顶截断）：
   - H_max 最敏感：c_r（μ*=818 m）≫ β_F（145）≈ c_s（142）> α_g
   - E_used 最敏感：α_g（μ*=138 Wh）> c_r（74）> η_m（32）
   → 「能爬多高」由恢复率支配，「耗多少电」由助力分担比例支配，二者不是同一组参数。

## [0.1.2-day1] — 2025-12-02（晚）

### 变更（按团队约定）
- **代码零注释、零文档字符串**：`src/*.py`、`tests/*.py` 中的 `#` 注释与所有 docstring 全部移除，
  说明统一搬进 `README.md` 第 3 节（逐模块函数表）与第 4 节（坑清单）。
- `config/parameters.yaml`、`config/scenarios.yaml` 的注释一并清除；字段含义、单位口径、
  `@参数id` 引用语法搬进 `README.md` §3.0，参数出处仍在每条记录的 `source` 字段里。
- 统一 LF 换行（此前 git 触碰后部分文件变 CRLF，导致按文本替换失效）。
- pyflakes 清零：删除 6 处无用导入（`hashlib`、`List`、`Optional`、`numpy as np` 等）、
  1 处无用局部变量（`cap`、`sc`）；测试里改用 `find_spec("scipy")` 探测依赖，避免「导入但未使用」。
- 修正文档里参数条目数 62 → 67（given 15 / literature 13 / assumption 36 / decision 3），
  此前漏算傍晚新增的 Tobler 两参数、`alpha_grav`、`p_electronics_idle`、`speed_floor`、`gait_phase_reference`。

### 验证
- 31 项测试全通过；`run_baseline` / `crosscheck` / `sensitivity` 三个入口输出不变（数值零漂移）。

## [0.2.0-day1] — 2025-12-02（收工前）

### 背景
B 提出：A 的模型还没建，仓库里却已经有完整物理实现和一堆结果。核对属实 —— 那套方程形式与 36 个参数
全是 B 为了让接口跑通自己填的，A 一条都没签。若照原样放着，C 会把占位数值写进论文，A 会以为模型已被实现
从而跳过"模型说明"这一步。按约定改为**隔离降级**。

### 变更
- 新增 `src/reference_impl/`：`metabolism / dynamics / risks / control / optimization / economics /
  run_baseline / crosscheck / sensitivity / paths` 整体迁入（`git mv`，保留历史）。
- `src/` 只留脚手架：`units / config / terrain / io_utils / plotting`。
- 输出改道：`results/provisional/{tables,figures,logs}`；`io_utils.set_log_dir()` 与
  `plotting.set_output_dir()` 提供切换点，脚手架本身不再硬编码结果目录。
- 测试拆分：`tests/test_scaffold.py`（12 项，B 的交付）/ `tests/test_reference_impl.py`（19 项）。
- 新增 `docs/pending_decisions.md`：6 个公式形式决策（F1–F6）、5 组参数簇、2 类编造数据、36 条参数全表。
  其中明确标出 **F5 膝力矩 k_τ 是拿 120 N·m 阈值反标定的，属循环论证**。
- 新增 `src/reference_impl/README.md`、`results/README.md`；README 顶部加横幅；模型说明书与论文加占位声明。

### 执行命令变更
`python -m src.run_baseline` → `python -m src.reference_impl.run_baseline`（其余两个脚本同理）。

### 验证
31 项测试通过，pyflakes 清零，数值与迁移前一致（未改任何物理逻辑，只改归属与输出路径）。

### 数据脱敏
- `data/terrain_scenarios.csv` → `data/terrain_scenarios_synthetic.csv`：文件名标明是构造数据；
- 删掉"十八盘/南天门/中天门/红门/回马岭"等真实地名（虚构坡度 + 真实地点是最容易被质疑的组合），
  每段 `note` 统一标"（构造）"；
- 新增 `data/README.md`：列含义、构造声明、换成实测数据的流程。

## [1.0.0] — 2026-12-06（按 A 签字版重写）

### 依据
《A→B 最终模型与参数交接说明 V1.0》+《最终模型公式说明 V2》+《最终参数主表.csv》+《关键参数文献核验表.csv》。
A 于 2026-12-05 签字，`meta.version` 升为 1.0.0、`frozen: true`。

### 公式层（P0）
- **Q1 静息项**：改用题目 `B·M`（1.2 W/kg），不再用 ACSM 3.5；3.5 只保留在测试做量纲自检。
- **Q1 台阶**：`G_eff` 只进 ACSM 代谢坡度项，**从 `P_grav` 去掉 `aug`**（原实现会高估助力功率）。
- **Q2 初始电量**：`E₀` 乘 `η_b`（放电效率 0.95）。
- **Q3 膝力矩重写**：删除 `knee_torque_coeff`（k_τ=3.2 系用 120 N·m 反标定，循环论证），
  改为 `τ=(M+L)[k₀+k₁sinθ+k₂f_s](1−s_τu)`，k₀=0.5(lit)、k₁=0.8(assumption)、k₂=0.66(derived)。
- **Q3 R2 重构**：删除 `c_g` 与退化的 `r2_index`，改为阈值事件 `δ>δ_crit` + 严重度 `ū`。
- **Q4 目标补全**：加入风险项与成本项，权重与归一化参考值入参数表（`obj_*`）。
  `grid_joint` 不再返回 NaN；`compare_joint_vs_hierarchical` 已实现并输出差额。
- **Q4 硬约束**：新增 `control.with_torque_limit`，策略层把 `τ_net` 钳在 120 N·m 以内。

### 工程层
- 新增 `monte_carlo.py`（10 参数均匀抽样、Wilson 区间、主导风险判定）、`run_q4.py`、`param_proxy.py`。
- `economics` 的低/高情景改从参数区间取，去掉裸数。
- 情景口径统一为 A 的单一参数集：删除按人群覆盖步速/初始疲劳/休息阈值的做法。
- 测试重写为 40 项，逐条对应 A 交接说明 §1.3/§2.3/§3.3/§4.4。
- 参数主表 76 条：given 15 / literature 14 / derived 1 / assumption 38 / decision 10 / numerical 8。

### 结果（`results/provisional/`）
观光 189.6 min 登顶、88.0 Wh；救援 204.6 min、115.3 Wh。R3 峰值 69.3 / 96.2 N·m。
MC：P(R3) 观光 0、救援 10.5%[7.0,15.5]；P(R1) 三工况均为 0；P(R2) 0.63（分布假设产物）。

### 需要 A 回话的三点（已写入 `docs/code_manual.md` §9 与 `docs/to_paper_writer.md` §6）
1. R1 在 1–4 kg 下恒为 0，断电风险没有量级；
2. 联合最优与分层解差额为 0（目标在电池维度单调 + 风险事件门控 + 网格粗）；
3. P(R2) 由 δ 的均匀假设决定，不是物理预测。

## [1.0.1] — 2026-12-06（不再等 A 回复，三条结论改为可引用的表述）

### 新增计算（不需要 A 拍板）
- `run_boundary.py` → `q3_r1_energy_boundary.csv`：1–4 kg 电池的"行程能量倍数"。
  结论：1 kg 仍支持 1.34×（救援）～1.76×（观光）本次行程，R1 是**选型边界**而非运行风险。
- `q3_r2_threshold_curve.csv`：δ_crit 从 0.04 到 0.20 的失配概率。
  解析式 `P=(0.20−δ_crit)/0.18`，δ_crit=0.10 时为 0.556（MC 200 次抽样给 0.630，2σ 内）。
- `q4_layering_gap.csv`：换两种"经验默认策略"重算，分层差额仍为 0。

### 关键发现（写进论文 §8.2）
联合与分层重合是**结构性**的：按电池质量切片后，每个质量下的最优策略都相同，且目标随质量单调递减
→ 两个决策维度解耦，分层次优代价为零。不是网格太粗，也不是巧合。

### 论文
- §7 全节重写：公式改为 `τ=(M+L)[k₀+k₁sinθ+k₂f_s](1−s_τu)`，R2 改阈值事件；
  R1 改述为选型边界；R2 明确"概率是假设的函数"；补 MC 与 Morris 结果表。
- §8.2 补解耦证据与"分层次优为零"的条件式结论；§8.4 补部署建议（观光 1 kg / 救援 2 kg / 备电策略）。
- 摘要结论与风险表述同步修正（删掉"主导风险反转"的错误说法）。
- AI 使用说明写草案，待团队确认。

## [1.2.0] — 2026-12-07（按《A类问题执行定案 V1》执行 A1–A8）

### 依据
《A类问题执行定案（最终版：B 改代码 + C 改论文）》V1，A 于 2026-12-07 拍板：A5 改回 [0.05,0.11]，A4 引入 c_imp，
其余按推荐。按 A 的顺序执行：A4 → A5 → A2 → A3 → A1+A7 → A6/A8 → 补测试 → 重跑。

### 公式层
- **A4 相位失配进轨迹**：`metabolism.power_breakdown` 新增 `phase_error` 参数与
  `ΔP_mis = c_imp·u·(δ/d_ref−1)·P_mech`（仅 δ>d_ref 且设备在身且 u>0）；`P_met` 加该项；
  返回 dict 增 `P_mismatch`；`metabolic_power` 透传；`dynamics.simulate_climb` 增 `phase_error` 并把
  `P_mismatch` 存成轨迹列；`monte_carlo` 把抽样 δ 传进仿真。`RiskReport` 增
  `r2_mismatch_power_w` / `r2_mismatch_energy_kj`（R2 的能量后果）。
- **A5 δ 区间**：`gait_phase_error` range `[0.02,0.20]` → `[0.05,0.11]`，与 source 的证据一致；
  `used_in` 补 Q1/Q2。
- **A2 扭矩守卫**：`torque_limit_assist` 语义从"上限"改为"下限 need"（基础力矩已 ≤ 限值时返回 0.0）；
  `control.with_torque_limit` 由 `min(u, cap)` 改为 `max(u, need)`——力矩随助力上升而下降，
  安全集是 `u ≥ u_need`。同时把守卫包到 `monte_carlo`、`run_boundary`、`run_baseline`，
  消除了"MC 高估 R3"的口径不一致。
- **A3 R3 合成量**：`s3 = clip((R3_exceedance − 0.8)/0.7, 0, 1)`（原为 >1 门控 + /1.5）；
  事件概率仍用 `P(R3>1)`，连续指标仍报 `τ_peak/τ_lim`。
- **A1 体能收益项**：`evaluate_candidate` 增加同候选的**无设备对照仿真**，输出
  `metabolic_kj_no_device` / `metabolic_relief_kj`；目标函数加 `+ wB·ΔE_met/B_ref`
  （`obj_w_benefit=0.20`、`obj_b_ref=5000 kJ`）。
- **A6 T_max**：新增参数 `t_max_hours`（8 h，区间 4–12，运营窗口假设）；`simulate_climb` 改为
  `t_max_h=None → p("t_max_hours")`；新增 `run_boundary.tmax_sweep` → `q2_tmax_sweep.csv`。
- **A7 网格**：`POLICY_GRID` 改为 A 给定的 12 条（θ_on 3/6/8/10，u_max 0.30–0.90），
  `run_boundary` 与 `run_q4` 同步；7 电池 × 12 策略 = 84 候选。
- **A8 F0**：新增 `run_baseline.f0_sweep`（0/0.05/0.15 × 两场景）→ `q2_f0_sweep.csv`。

### 连带修正
- `sensitivity` 加入 `c_imp`（A 要求"必做敏感性"），并统一到 guard + phase_error 口径。
- `run_q4` 的网格表增加 `metabolic_kj` / `metabolic_kj_no_device` / `metabolic_relief_kj` 三列。
- 删除 `paper/references.bib` 中误标为 ACSM 方程的条目（该 DOI 实为 Browning 2013）。

### 结果变化（重要）
- **主导风险变成 A 预期的"游客 R2、救援 R3"**：P(R2)=0.205（解析 0.167 @ δ_crit=0.10）；
  P(R3)=0（观光）/ **0.005（救援）**。后者比 v1.1.0 的 0.105 低一个量级，是 A2 修好后的必然结果——
  守卫会把助力抬到 `u_need`，所以超限只发生在"满助力仍压不住"的抽样里，正确读法是**守卫饱和率**。
- **Q4 最优**：观光 J=0.6675（1.0 kg，6°/0.30）、救援 J=0.6468（1.0 kg，8°/0.90）；两种分层顺序差额全为 0。
- **发现一个需要 A 拍板的口径问题**：观光 J 最优 `u_max=0.30` 几乎不助力，代谢比不设备时**高 127.9 kJ**；
  收益项 `0.20×ΔE/5000` 太小，压不过耗电项。临界值可算：**wB > 0.22 才会翻到"收益 > 0"的解**
  （该解为 8°/0.75，ΔE=+31.1 kJ，189.6 min）。已写入 `docs/code_manual.md` §6.3 与
  `docs/to_paper_writer.md` §6，**未擅自改权重**。
- **T_max 4–12 h 全部不触发**（189.6 min 登顶）；**F0 只买时间**（观光 189.6/189.6/194.6 min，救援 199.6/204.6/209.6，全登顶）。
- 无休息停止点 544.6 m / 73.9 min（带设备与助力、休息关闭）。

### 校验
参数 80 条（given 15 / literature 13 / derived 1 / assumption 36 / decision 9 / numerical 6）；
测试 44 项（新增 A2/A3/A4 三条，A4 拆成两条），`pytest -q` 全通过；pyflakes 清零。

### 已知未决
- O-1 负重每 kg 的坡度代价可能被 ACSM 系数高估（影响助力净收益 ±10–15%）
- O-2 缺同款设备同坡度的助力—代谢实测数据（χ、α_g、P_max 的标定依据）
- O-3 步态相位误差→附加能耗缺定量关系（R₂ 目前只能给相对指标）
- O-4 台阶能耗缺实测（c_s = 0.30 为假设）
- O-9 给定剖面太短会使 H_max 饱和在山顶（游客基准参数下登顶后 F 仅 0.56），
  做高程敏感性必须用延长剖面；论文里须说明用的是哪条剖面
