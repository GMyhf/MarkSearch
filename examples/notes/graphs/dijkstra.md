---
title: Dijkstra 最短路径算法
tags: [graph, shortest-path, algorithm]
date: 2026-10-12
---

# Dijkstra 最短路径算法

Dijkstra 算法用于求解**非负权图**中的单源最短路径问题。

## 算法流程与复杂度
使用 [[binary-heap|二叉堆]] 维护待扩展顶点集合：
1. 初始化起点距离 `dist[s] = 0`，其余为无穷大。
2. 每次从最小堆中弹出距离最小的顶点 `u`，对其邻边 `(u, v, w)` 执行松弛操作。
3. 时间复杂度：`O((V + E) log V)`。

## 局限与进阶
- 不能处理负权边（需改用 Bellman-Ford 或 SPFA）。
- 当只需计算单点到单点的最短路且存在合理启发函数时，可使用 [[a-star]] 显著减少扩展节点数。

前置知识：[[bfs-dfs]]。
