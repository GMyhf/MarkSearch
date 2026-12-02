---
title: A* 启发式搜索算法
tags: [graph, search, heuristic, algorithm]
date: 2026-10-14
---

# A* 启发式搜索算法

A* 算法在 [[dijkstra]] 的基础上引入启发函数 `h(n)`，以 `f(n) = g(n) + h(n)` 作为优先队列排序依据。

## 最优性条件
- **可采纳性（Admissible）**：对任意节点 `n`，`h(n)` 不超过从 `n` 到终点的真实最短距离。
- **一致性（Consistent）**：对任意边 `(u, v)`，满足 `h(u) <= w(u, v) + h(v)`。

当 `h(n) = 0` 时，A* 退化为 [[dijkstra]]。常见启发函数包括曼哈顿距离和欧几里得距离。
