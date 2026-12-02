# results/

## provisional/ —— 占位结果，不得引用

`results/provisional/` 下的全部表格与图，由 `src/reference_impl/` 生成，用的是 B 自己填的
占位公式与占位参数（清单：`docs/pending_decisions.md`）。

**这些数字不能进论文，也不能在组会上当结论汇报。** 它们只证明三件事：

1. 数据管道是通的（参数 → 仿真 → CSV → 图）；
2. 数值方法是稳的（RK4 与 scipy 自适应解一致到 0.12 s / 0.005 m）；
3. 接口是冻结的（Q1 的输出能直接喂给 Q2，Q2 的轨迹能直接喂给 Q3）。

## 正式结果放哪里

A 在 `docs/pending_decisions.md` 上签字、B 按签字改完代码并重跑之后，正式结果直接写在
`results/tables/`、`results/figures/`、`results/logs/`（即上一层，不带 provisional）。

在那一刻之前，上层三个目录应当是空的 —— 空了才说明没有假数据混进来。
