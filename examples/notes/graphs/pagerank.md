---
title: PageRank 与知识图谱中心性
tags: [graph, ranking, algorithm]
date: 2026-10-16
---

# PageRank 与知识图谱中心性

PageRank 通过随机游走模型衡量有向图中各个节点的重要性：被越多重要节点指向的节点，其得分越高。

## 迭代公式
`PR(u) = (1 - d) / N + d * sum(PR(v) / out_degree(v))`

其中阻尼系数 `d` 通常取 `0.85`。在笔记知识图谱中，高 PageRank 的笔记往往是核心概念枢纽（如索引页或基础算法笔记）。

相关基础：[[bfs-dfs]]。
