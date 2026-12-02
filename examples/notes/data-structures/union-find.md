---
title: 并查集 (Union-Find / Disjoint Set)
tags: [data-structure, graph]
date: 2026-10-08
---

# 并查集 (Union-Find / Disjoint Set)

并查集用于高效维护不相交集合的合并（Union）与查询（Find）操作。

## 两项关键优化
1. **路径压缩（Path Compression）**：在 `find` 过程中将节点直接挂到根节点下。
2. **按秩合并（Union by Rank / Size）**：总是将较小的树合并到较大的树下。

结合这两项优化后，单次操作的均摊时间复杂度为 `O(alpha(N))`（反阿克曼函数，近似常数）。

常用于连通分量检测与最小生成树算法 [[kruskal-mst]]（待补充笔记，此处为演示断链检测）。
