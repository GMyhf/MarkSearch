---
title: 哈希表与冲突解决 (Hash Table)
tags: [data-structure, hashing]
date: 2026-10-06
---

# 哈希表与冲突解决 (Hash Table)

哈希表通过哈希函数将键映射到数组桶中，实现平均 `O(1)` 时间复杂度的插入、删除与查找。

## 常见冲突解决策略
- **拉链法（Separate Chaining）**：每个桶维护链表或动态数组。
- **开放定址法（Open Addressing）**：线性探测、二次探测或双重哈希。

在 [[inverted-index]] 中，词项到倒排列表的映射正是依赖哈希表实现快速定位，从而避免遍历整篇文档。
