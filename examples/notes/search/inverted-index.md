---
title: 倒排索引原理与实现 (Inverted Index)
tags: [search, indexing, data-structure]
date: 2026-10-18
---

# 倒排索引原理与实现 (Inverted Index)

传统文本查找需要逐篇扫描全部文档，复杂度为 `O(N * L)`。倒排索引通过建立「词项 -> 出现该词的文档列表（Posting List）」的映射，把查询时间缩短到仅与命中文档数成正比。

## 核心组成
1. **词典（Dictionary）**：由 [[hash-table|哈希表]] 实现，支持 `O(1)` 定位词项。
2. **倒排列表（Postings）**：记录每篇命中文档的词频 `tf` 与标题词频 `title_tf`。
3. **辅助结构**：结合 [[trie|Trie 前缀树]] 实现搜索框自动补全。

检索得到候选文档后，通常交由 [[bm25-ranking|BM25]] 计算相关性得分并排序。
