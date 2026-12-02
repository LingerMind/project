# reference_impl —— 参考实现，不是模型

## 这个包是什么

B（代码）为了让接口、数据结构、数值方法能端到端跑通，**自己先填了一套物理与决策逻辑**。
它证明"接口能对接"，不代表"模型是对的"。

包里的每个公式形式、每个系数都是 B 的占位选择，**A（建模）从未确认**。清单见
`docs/pending_decisions.md`，里面逐条列了：我写了什么、问题在哪、A 需要给什么答复。

## 里面有什么

| 模块 | 内容 | 归属 |
|---|---|---|
| `metabolism.py` | ACSM/Pandolf/Minetti 三种能耗 + 台阶、疲劳、助力修正 | 公式形式归 A（F1–F4），代码骨架归 B |
| `dynamics.py` | 四状态 ODE、RK4、事件定位、休息策略、断电切换 | ODE 右端归 A（F6），积分与事件机制归 B |
| `risks.py` | 三类风险指标、膝力矩 | 全部归 A（F5 尤其危险） |
| `control.py` | 三种助力策略 | 策略形式归 A，接口归 B |
| `optimization.py` / `economics.py` | 网格优化、成本效益 | 目标函数归 A/C，算账归 B |
| `run_baseline.py` / `crosscheck.py` / `sensitivity.py` | 三个驱动脚本 | 归 B |
| `paths.py` | 输出目录固定为 `results/provisional/` | 归 B |

## 为什么隔离在这里

1. 代码能跑 ≠ 模型成立。混在 `src/` 根目录会让人误以为这是定稿实现。
2. `results/provisional/` 里的数字**不得进入论文**。C 引用前必须等 A 签字。
3. 以后 A 给出正式模型，可以整包替换，`src/` 里的脚手架（单位、配置、地形结构、出图、复现）不受影响。

## 转正流程

1. A 在 `docs/pending_decisions.md` 对应行写下答复；
2. B 按答复改 `config/parameters.yaml` 与该模块；
3. 重跑 `python -m src.reference_impl.run_baseline`；
4. 结果从 `results/provisional/` 迁到 `results/`，去掉 provisional 前缀；
5. 该模块可留在本包（只要 A 签过字），或按 A 的意思重写到 `src/`。

## 跑法

```bash
python -m src.reference_impl.run_baseline
python -m src.reference_impl.crosscheck
python -m src.reference_impl.sensitivity
```
