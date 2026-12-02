# AI 协作过程与关键设计决策记录

本文档记录项目开发过程中 3 个具有代表性的任务拆解、审查判断与改进案例，展示如何通过独立验证对 AI 生成的结果负责。

---

## 案例一：中文分词方案的工程取舍（零依赖 vs 外部库）

- **背景**：项目需要同时支持中文与英文 Markdown 笔记检索。最初方案考虑引入 `jieba` 分词库。
- **判断与调整**：为了满足评阅环境“拉下来即可运行、不因网络或 C 扩展编译失败”的复现要求，否决了引入外部 NLP 依赖的方案，改用自研的正则 + 中文 `unigram + bigram` 混合索引策略：
  - 建索引时同时写入中文单字和相邻双字，保证单字查询与多字词组查询均可命中；
  - 查询多字中文（如“最短路径”）时优先切分为 bigram（`最短`、`短路`、`路径`），避免高频单字拉低排序区分度。
- **验证**：在 13 篇中英文示例笔记上检索 `"最短路径 dijkstra"`，最相关的 `graphs/dijkstra.md` 稳定排在第 1 位（BM25 = 7.2528），且零外部依赖即可运行全部测试。

---

## 案例二：Web API 测试与端口/沙盒解耦

- **背景**：第一版 `tests/test_graph_web.py` 在测试中启动 `ThreadingHTTPServer` 并通过 `urllib.request` 发起真实环回请求。在受限沙盒环境下运行时，虽然前 19 项核心测试全部通过，但该集成测试因环境禁止 socket 连接而报错 `PermissionError: [Errno 1] Operation not permitted`。
- **审查与改进**：没有简单删掉 Web 测试，而是重构了 `src/web/server.py`，将路由解析、参数校验、状态码判断与 JSON 序列化逻辑抽离为纯函数 `dispatch_request(engine, method, raw_path)`，`MarkSearchHandler` 仅负责薄封装的 socket I/O。
- **收益与验证**：架构解耦度更高，且 `TestWebServerAPI` 可以在任意离线或受限环境下稳定测试 `/`, `/api/stats`, `/api/search`, `/api/autocomplete`, `/api/graph`, `/api/graph/path` 以及 400/404 异常响应，20 项测试总耗时降至 `0.12s`。

---

## 案例三：算法正确性的“双实现对照”验证

- **背景**：BM25 打分、最小堆 Top-K 和空间优化版 Levenshtein 编辑距离在细节上容易出现边界误差（如并列分数的稳定性、早停剪枝误剪合法候选）。
- **验证方法**：
  1. 在 `MarkSearchEngine` 中单独实现暴力线性扫描基线 `linear_scan_search()`，在单元测试中对中英文、OR/AND、标签过滤等多种查询逐一比对两种实现的排序与浮点得分（误差 `< 1e-6`）。
  2. 在 `tests/test_trie_fuzzy.py` 中编写标准 $O(mn)$ 二维 DP 参考实现 `_naive_edit_distance`，与滚动一维数组 + 剪枝版本进行交叉验证。
  3. 编写 `experiments/benchmark.py` 实测剪枝与数据结构优化的真实加速比（倒排索引 54.5x、Trie 7.3x、剪枝编辑距离 5.7x），确保所有结论均有实测数据支撑。
