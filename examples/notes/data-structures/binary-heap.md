---
title: 二叉堆与优先队列 (Binary Heap)
tags: [data-structure, heap, priority-queue]
date: 2026-10-03
---

# 二叉堆与优先队列 (Binary Heap)

二叉堆是一种基于完全二叉树实现的优先队列，常用数组存储，父子节点下标满足 `parent = (i - 1) // 2`、`left = 2*i + 1`、`right = 2*i + 2`。

## 复杂度
- 插入 `heappush`：`O(log N)`
- 弹出最值 `heappop`：`O(log N)`
- 建堆 `heapify`：`O(N)`
- Top-K 筛选：维护大小为 K 的最小堆，时间复杂度 `O(N log K)`，优于全排序 `O(N log N)`。

## 典型应用
1. [[dijkstra|Dijkstra 最短路径]] 中快速取出当前距离最小的顶点。
2. [[bm25-ranking|BM25 相关性排序]] 中从大量候选文档里高效筛选 Top-K 检索结果。
3. Huffman 编码树构建。
