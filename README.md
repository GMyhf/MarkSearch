# MarkSearch — 本地 Markdown 笔记全文检索引擎与知识图谱分析工具

> 一个**零第三方依赖**（纯 Python 3.9+ 标准库 + 原生 HTML/SVG）的本地 Markdown 笔记检索与知识图谱分析系统，提供 **CLI 命令行** 与 **本地 Web 交互界面** 双入口。

---

## 1. 项目背景与目标

### 面向谁 & 解决什么问题
在日常学习与编程实践中，课程笔记通常以零散的 Markdown 文件分散保存在多个子目录中。随着笔记数量增长，使用系统的文件名查找或编辑器内置的暴力文本匹配（`grep`）存在明显不足：
1. **检索无相关性排序**：无法区分“标题核心命中”和“正文偶发提及”。
2. **输入体验弱**：不支持词典前缀自动补全，也不支持拼写输错时的容错提示。
3. **缺乏知识结构视角**：无法直观看到笔记之间的双向引用关系，难以及时发现**断链**、**孤立笔记**或两个知识点之间的**关联路径**。

### 已完成核心功能
- **中英文混合全文检索（BM25 + 最小堆 Top-K）**：支持 `OR` / `AND` 查询模式、按标签筛选、标题权重加成与关键词上下文高亮摘要。
- **实时前缀自动补全（Trie 前缀树）**：按文档频次返回 Top-K 候选词条。
- **拼写容错纠错（Levenshtein 编辑距离）**：查询无精确命中时自动推荐最相近词条。
- **知识图谱与链接诊断（有向图 + BFS/DFS/PageRank）**：自动解析 `[[WikiLink]]` 与相对 Markdown 链接，支持 BFS 最短关联路径查询、孤立笔记检测、断链检测、弱连通分量划分、有向环检测及 PageRank 核心笔记评估。
- **CLI 与本地 Web 双入口**：支持命令行快速查询、导出 JSON 索引、以及浏览器交互式检索与 SVG 图谱可视化。

---

## 2. 课程知识与核心设计

### 2.1 系统架构
核心算法完全集中在 `src/core/`，与命令行入口 `src/cli.py` 和 Web 服务层 `src/web/` 彻底解耦：

```text
MarkSearch/
├── src/
│   ├── core/
│   │   ├── tokenizer.py       # 中英文零依赖分词（英文小写词元 + 中文 unigram/bigram）
│   │   ├── parser.py          # Markdown Frontmatter / 标签 / WikiLink / 相对链接解析
│   │   ├── inverted_index.py  # 倒排索引 + BM25 相关性打分 + 最小堆 Top-K + 摘要高亮
│   │   ├── trie.py            # Trie 前缀树（插入、删除剪枝、Top-K 补全）
│   │   ├── fuzzy.py           # 空间优化 Levenshtein 编辑距离 + 长度/行最小值剪枝
│   │   ├── graph.py           # 笔记引用有向图（BFS 最短路、连通分量、三色 DFS 判环、PageRank）
│   │   └── engine.py          # 统一引擎门面 + 暴力线性扫描基线（用于对照验证与压测）
│   ├── cli.py                 # 命令行工具入口
│   └── web/
│       ├── server.py          # 纯标准库本地 HTTP 服务与无状态请求分发器
│       └── static/index.html  # 单页 Web 前端（搜索、补全、文档预览、SVG 知识图谱）
├── examples/notes/            # 13 篇数据结构与算法课程示例笔记（开箱即演示）
├── tests/                     # 20 项单元测试与 API 集成测试
├── experiments/benchmark.py   # 3 组可复现性能基准对比实验脚本
├── docs/                      # 实验报告、AI 协作记录与界面截图 (`images/`)
├── requirements.txt           # 依赖说明（零外部依赖）
├── LICENSE                    # MIT 许可证
└── README.md                  # 项目主文档
```

### 2.2 核心数据结构、算法与复杂度分析

| 模块 | 数据结构与算法 | 时间复杂度 | 空间复杂度 | 设计取舍说明 |
| :--- | :--- | :--- | :--- | :--- |
| **分词器** | 正则切分 + 中文 Unigram/Bigram | $O(L)$ | $O(L)$ | 不引入 `jieba` 等重型外部库，保证零依赖复现；建索引保留 unigram+bigram，查询多字中文优先 bigram 以提高短语排序精度。 |
| **倒排索引** | 哈希表 + 倒排列表 (`dict[term, dict[doc_id, Posting]]`) | 建索引 $O(\sum L_i)$；查询 $O(\sum_{t \in Q} df(t))$ | $O(\sum U_i)$ | 相比 $O(N \cdot L)$ 暴力扫描，查询耗时仅与命中文档数相关；`AND` 模式按词项文档频次从小到大求交集以尽早剪枝。 |
| **相关性排序与 Top-K** | Okapi BM25 + 大小为 $K$ 的最小堆 | $O(M \log K)$ | $O(K)$ | BM25 通过 $k_1=1.5$ 控制词频饱和、$b=0.75$ 做文档长度归一化并叠加标题权重；当命中数 $M \gg K$ 时，最小堆优于 $O(M \log M)$ 全排序。 |
| **自动补全** | Trie 前缀树 + 迭代 DFS + Top-K | 插入/查找 $O(L)$；补全 $O(P + S \log K)$ | $O(\sum L_i)$ | 先 $O(P)$ 定位前缀子树，避免线性扫描整个词表；使用迭代 DFS 避免极端长词导致 Python 递归栈溢出。 |
| **拼写纠错** | 动态规划（Levenshtein 编辑距离）+ 双重剪枝 | 单次对比 $O(mn)$（剪枝后大幅下降） | $O(\min(m, n))$ | 采用滚动一维数组将空间从 $O(mn)$ 优化到 $O(\min(m, n))$；通过长度差过滤与 DP 行最小值超阈值提前终止实现剪枝。 |
| **知识图谱** | 正/反向邻接表 + BFS / 三色 DFS / PageRank | BFS/DFS 均为 $O(V + E)$ | $O(V + E)$ | 无权图下 BFS 保证找到最少跳数的关联路径；三色标记 DFS 检测循环引用；阻尼系数 $d=0.85$ 的迭代 PageRank 识别枢纽笔记。 |

---

## 3. 安装与运行

### 环境要求
- **Python 3.9+**（已实测于 Python 3.9.6）
- **外部依赖**：无（全部核心功能、测试与 Web 服务均仅使用 Python 标准库）

### 快速上手（使用自带示例笔记库）

```bash
# 1. 进入项目目录
cd MarkSearch

# 2. 查看示例笔记库索引与图谱统计
python3 -m src.cli stats examples/notes

# 3. 全文检索（支持中英文、OR/AND 模式、标签过滤）
python3 -m src.cli search examples/notes "最短路径 dijkstra"
python3 -m src.cli search examples/notes "倒排索引 bm25" --mode and
python3 -m src.cli search examples/notes "dijktra"   # 演示拼写容错提示

# 4. Trie 前缀自动补全
python3 -m src.cli autocomplete examples/notes "dij"

# 5. 知识图谱诊断与 BFS 最短关联路径
python3 -m src.cli graph examples/notes
python3 -m src.cli graph examples/notes --path dp/edit-distance.md graphs/a-star.md

# 6. 启动本地 Web 交互界面（默认 http://127.0.0.1:8000/）
python3 -m src.cli serve examples/notes --port 8000
```

也可以将 `examples/notes` 替换为你自己的任意本地 Markdown 笔记目录路径。

---

## 4. 功能展示

### CLI 检索与图谱分析示例输出

```text
$ python3 -m src.cli search examples/notes "最短路径 dijkstra"
Query: '最短路径 dijkstra' | Mode: OR | Hits: 6 | Time: 1.092 ms
------------------------------------------------------------------------
1. [7.2528] Dijkstra 最短路径算法  (graphs/dijkstra.md)
   Tags: #graph #shortest-path #algorithm | Matched: 最短, 短路, 路径, dijkstra
   Dijkstra 最短路径算法 Dijkstra 算法用于求解非负权图中的单源最短路径问题...

$ python3 -m src.cli search examples/notes "dijktra"
Query: 'dijktra' | Mode: OR | Hits: 0 | Time: 0.497 ms
------------------------------------------------------------------------
No matching notes found.
Did you mean: dijkstra (dist=1, df=5)

$ python3 -m src.cli graph examples/notes
Graph Summary: 13 notes, 29 links, 2 components, 1 orphans, 1 broken links
Top Notes by PageRank:
  - graphs/dijkstra.md (Dijkstra 最短路径算法) | PR=0.1521 | in=4 out=3
  - search/inverted-index.md (倒排索引原理与实现 (Inverted Index)) | PR=0.1521 | in=4 out=3
Orphan Notes (in=0, out=0):
  - misc/git-cheatsheet.md
Broken Links:
  - data-structures/union-find.md -> kruskal-mst
```

### Web 交互界面
启动 `python3 -m src.cli serve examples/notes` 后访问 `http://127.0.0.1:8000/`，可交互体验全文检索、标签筛选、双向链接预览与 SVG 知识图谱分析：

#### 1. 笔记库总览与双向引用预览
![MarkSearch 笔记总览与双向链接预览](docs/images/ui-overview.png)

#### 2. 标签筛选与文档详情查看
![MarkSearch 标签筛选与文档详情](docs/images/ui-tag-filter.png)

#### 3. 知识图谱、PageRank 中心性与路径分析
![MarkSearch 知识图谱与诊断](docs/images/ui-knowledge-graph.png)

---

## 5. 测试与性能对比实验

### 5.1 自动化测试（20 项测试全部通过）

运行命令：
```bash
python3 -m unittest discover -s tests -v
```

测试覆盖：
- **算法正确性对照**：
  - 倒排索引 BM25 搜索结果与暴力线性扫描基线 (`linear_scan_search`) 在 OR/AND、标签过滤、中英文查询下的**排序与得分严格一致**（精度 `1e-6`）。
  - 最小堆 Top-K (`use_heap=True`) 与全排序 (`use_heap=False`) 结果完全一致。
  - 空间优化版 Levenshtein 编辑距离与标准二维 DP 参考实现逐项一致。
- **边界与异常情况**：空查询、纯空白/纯标点查询、`top_k=0`、不存在的目录（抛出 `FileNotFoundError`）、非法查询模式（抛出 `ValueError` / HTTP 400）、不存在的文档 ID（HTTP 404）、增量增删改同步、不可达孤立节点最短路返回 `None`、代码块内伪标签/伪链接过滤。

### 5.2 性能基准对比实验

运行命令：
```bash
python3 experiments/benchmark.py
```

完整报告见 [docs/benchmark_results.md](docs/benchmark_results.md)，核心实测结果如下：

#### 实验一：倒排索引 vs 暴力线性扫描（平均单次查询耗时）

| 文档数 (N) | 建索引耗时 (ms) | 倒排索引 (ms) | 暴力扫描 (ms) | 加速比 |
| :---: | :---: | :---: | :---: | :---: |
| 50 | 15.14 | 1.404 | 8.362 | **6.0x** |
| 200 | 58.73 | 1.625 | 29.860 | **18.4x** |
| 500 | 150.35 | 2.021 | 73.699 | **36.5x** |
| 1000 | 310.42 | 2.659 | 145.029 | **54.5x** |

#### 实验二：Trie 前缀自动补全 vs 线性遍历词表（Top-8）

| 词表规模 (V) | Trie 平均耗时 (ms) | 线性扫描平均耗时 (ms) | 加速比 |
| :---: | :---: | :---: | :---: |
| 1000 | 0.0130 | 0.0656 | **5.0x** |
| 5000 | 0.0493 | 0.3148 | **6.4x** |
| 20000 | 0.1737 | 1.2623 | **7.3x** |

#### 实验三：剪枝编辑距离 vs 无剪枝编辑距离（词表 V = 8000，max_dist = 2）

| 方案 | 单次拼写纠错平均耗时 (ms) | 加速比 |
| :--- | :---: | :---: |
| 无剪枝 Levenshtein DP | 170.18 | 1.0x |
| 长度过滤 + 行最小值早停剪枝 | 29.76 | **5.7x** |

---

## 6. 局限与后续改进

1. **中文分词粒度**：为保持零外部依赖，目前采用 unigram + bigram 索引策略，对极少数跨词边界的中文二元组可能产生轻微召回噪声；后续可提供可选的词典最大正向匹配分词器。
2. **内存索引规模**：当前索引常驻内存，适合个人数千至上万篇笔记；若扩展到十万级文档，可进一步引入分块倒排文件与增量监听（filesystem watch）。
3. **图谱布局**：前端采用环形 SVG 布局，在 10–50 篇笔记下清晰稳定；文档数更多时可升级为力导向布局（Force-Directed Layout）并支持缩放拖拽。

---

## 7. 来源与 AI 使用声明

```text
使用工具：AI 编程助手（Antigravity / Gemini）
参与环节：选题讨论、系统架构拆解、核心模块与前端代码编写、单元测试与基准测试脚本生成、文档整理
本人完成的设计、修改与判断：确定选题范围与“零第三方依赖”的工程约束；审查核心数据结构（倒排索引、BM25、Trie、编辑距离、图算法）的复杂度与正确性；核对测试与性能实验结果并完成最终验收与文档定稿
验证方法及结果：运行 20 项单元测试与 API 集成测试全部通过（含倒排索引 vs 暴力扫描一致性对照、堆 Top-K vs 全排序对照、编辑距离 vs 二维 DP 对照）；运行 benchmark.py 实测并记录三组定量对比数据
代表性协作案例或记录位置：docs/ai_collaboration.md
引用与复用的外部资源：算法公式参考 Okapi BM25、Levenshtein 编辑距离与 PageRank 标准定义，全部代码为本项目独立实现，无直接复制外部仓库代码
```

---

## License

本项目采用 [MIT License](LICENSE) 开源。
