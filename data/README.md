# data/

## `terrain_scenarios_synthetic.csv`

四条**人工构造**的地形剖面，用于验证地形数据结构和跑通仿真管道。

- 不是测绘数据，没有任何来源；坡度、踢面高、台阶覆盖率都是按常识设定的。
- 文件名带 `synthetic`，每段 `note` 标了（构造），**不要**把它当某个真实景区的剖面引用。
- 四条剖面：`baseline`（4000 m / 1023 m 爬升）、`gentle`（4320 m / 632 m）、`steep`（3000 m / 1209 m）、`stair_heavy`（3200 m / 934 m）。

列含义：

| 列 | 含义 |
|---|---|
| `profile_id` | 剖面名，`TerrainProfile.from_csv()` 用它筛选 |
| `seg_id` | 段序号 |
| `s_start_m` | 该段起点的沿坡里程 |
| `length_m` | 段长（沿坡面，不是水平投影） |
| `slope_deg` | 坡度角 |
| `step_height_m` | 踢面高，0 表示纯坡道 |
| `step_fraction` | 段内台阶覆盖比例 |
| `surface` | 路面类型，仅作标注 |
| `note` | 说明，统一带"（构造）" |

## 换成真实数据时

1. 新文件命名为 `terrain_<景区>_survey.csv`，保持同样的列；
2. 每段 `note` 写清数据来源（公开高程点 / 实地 GNSS / 步数统计）；
3. 在 `config/scenarios.yaml` 里把 `terrain` 指向新剖面 id；
4. 合成剖面继续留着做敏感性对比，别删 —— 论文里"合成 vs 实测"的差异本身是个结论。
