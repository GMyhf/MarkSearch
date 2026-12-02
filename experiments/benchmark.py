"""Reproducible performance benchmarks comparing MarkSearch data structures against baselines.

Experiments:
1. Inverted Index (BM25 + Min-Heap Top-K) vs Brute-Force Linear Scan across corpus sizes.
2. Trie Prefix Autocomplete vs Linear Vocabulary Scan across vocabulary sizes.
3. Early-Exit Pruned Levenshtein DP vs Unpruned Levenshtein DP for fuzzy spell-checking.

Usage:
    python3 experiments/benchmark.py
"""

from __future__ import annotations

import heapq
import random
import sys
import time
from pathlib import Path
from typing import Dict, List, Tuple

# Ensure project root is importable when running as a standalone script
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.core.engine import MarkSearchEngine
from src.core.fuzzy import edit_distance
from src.core.trie import Trie

TECH_WORDS = [
    "algorithm", "analysis", "array", "avl", "backtracking", "balance", "bfs",
    "binary", "bm25", "branch", "breadth", "cache", "complexity", "component",
    "compression", "cycle", "dag", "depth", "dfs", "dijkstra", "disjoint",
    "distance", "dynamic", "edge", "edit", "fibonacci", "flow", "graph",
    "greedy", "hash", "hashing", "heap", "heuristic", "huffman", "index",
    "inverted", "kruskal", "levenshtein", "linked", "list", "markdown",
    "matrix", "memoization", "merge", "minimax", "network", "node", "orphan",
    "pagerank", "path", "posting", "prefix", "prim", "priority", "pruning",
    "queue", "quicksort", "ranking", "recursion", "redblack", "search",
    "segment", "shortest", "snippet", "sorting", "stack", "string", "suffix",
    "table", "tfidf", "token", "topological", "tree", "trie", "union",
    "vertex", "weight", "wikilink",
]

CJK_PHRASES = [
    "数据结构", "算法分析", "最短路径", "倒排索引", "前缀树", "动态规划",
    "编辑距离", "优先队列", "二叉堆", "哈希表", "连通分量", "知识图谱",
    "相关性排序", "自动补全", "时间复杂度", "空间复杂度",
]


def _generate_synthetic_notes(n_docs: int, seed: int = 42) -> List[Tuple[str, str]]:
    rng = random.Random(seed)
    docs: List[Tuple[str, str]] = []
    for i in range(n_docs):
        title_words = rng.sample(TECH_WORDS, 3)
        tags = rng.sample(["algo", "ds", "graph", "search", "dp", "notes"], 2)
        body_words = [rng.choice(TECH_WORDS) for _ in range(95)]
        body_cjk = [rng.choice(CJK_PHRASES) for _ in range(12)]
        raw = (
            f"---\ntitle: Note {i} {' '.join(title_words)}\n"
            f"tags: [{', '.join(tags)}]\n---\n\n"
            f"# Note {i} {' '.join(title_words)}\n\n"
            + " ".join(body_words)
            + "\n\n"
            + " ".join(body_cjk)
            + "\n"
        )
        docs.append((f"synth/note_{i:04d}.md", raw))
    return docs


def benchmark_search(sizes: List[int] = [50, 200, 500, 1000]) -> List[Dict[str, float]]:
    queries = [
        "dijkstra shortest path",
        "inverted index bm25",
        "倒排索引 相关性排序",
        "trie prefix autocomplete",
        "dynamic programming edit distance",
    ]
    results: List[Dict[str, float]] = []

    for n in sizes:
        docs = _generate_synthetic_notes(n)
        engine = MarkSearchEngine()
        t_build0 = time.perf_counter()
        for doc_id, raw in docs:
            engine.index.add_document(
                __import__("src.core.parser", fromlist=["parse_markdown_text"]).parse_markdown_text(
                    raw, doc_id=doc_id
                )
            )
        build_ms = (time.perf_counter() - t_build0) * 1000.0

        # Warmup
        engine.search(queries[0], top_k=10, fuzzy_fallback=False)

        repeats = 5
        t_idx0 = time.perf_counter()
        for _ in range(repeats):
            for q in queries:
                engine.search(q, top_k=10, fuzzy_fallback=False)
        idx_avg_ms = (time.perf_counter() - t_idx0) * 1000.0 / (repeats * len(queries))

        t_lin0 = time.perf_counter()
        for q in queries:
            engine.linear_scan_search(q, top_k=10)
        lin_avg_ms = (time.perf_counter() - t_lin0) * 1000.0 / len(queries)

        speedup = lin_avg_ms / idx_avg_ms if idx_avg_ms > 0 else 0.0
        results.append(
            {
                "n_docs": n,
                "build_ms": round(build_ms, 2),
                "index_ms": round(idx_avg_ms, 3),
                "linear_ms": round(lin_avg_ms, 3),
                "speedup": round(speedup, 1),
            }
        )
    return results


def benchmark_autocomplete(vocab_sizes: List[int] = [1000, 5000, 20000]) -> List[Dict[str, float]]:
    rng = random.Random(123)
    prefixes = ["alg", "bin", "dij", "gra", "inv", "tri", "dyn", "sea"]
    results: List[Dict[str, float]] = []

    for v in vocab_sizes:
        vocab: Dict[str, int] = {}
        trie = Trie()
        for i in range(v):
            base = TECH_WORDS[i % len(TECH_WORDS)]
            term = f"{base}_{i}" if i >= len(TECH_WORDS) else base
            freq = rng.randint(1, 500)
            vocab[term] = freq
            trie.set_weight(term, freq)

        repeats = 20
        t_trie0 = time.perf_counter()
        for _ in range(repeats):
            for p in prefixes:
                trie.autocomplete(p, limit=8)
        trie_avg_ms = (time.perf_counter() - t_trie0) * 1000.0 / (repeats * len(prefixes))

        t_scan0 = time.perf_counter()
        for _ in range(repeats):
            for p in prefixes:
                matches = [(-w, term) for term, w in vocab.items() if term.startswith(p)]
                heapq.nsmallest(8, matches)
        scan_avg_ms = (time.perf_counter() - t_scan0) * 1000.0 / (repeats * len(prefixes))

        results.append(
            {
                "vocab_size": v,
                "trie_ms": round(trie_avg_ms, 4),
                "linear_ms": round(scan_avg_ms, 4),
                "speedup": round(scan_avg_ms / trie_avg_ms if trie_avg_ms > 0 else 0.0, 1),
            }
        )
    return results


def benchmark_fuzzy(vocab_size: int = 8000) -> Dict[str, float]:
    vocab = [f"{TECH_WORDS[i % len(TECH_WORDS)]}{i}" for i in range(vocab_size)]
    queries = ["dijktra", "algoritm", "inveted", "levenshtien", "heurstic"]

    t0 = time.perf_counter()
    for q in queries:
        for cand in vocab:
            edit_distance(q, cand, max_dist=None)
    unpruned_ms = (time.perf_counter() - t0) * 1000.0 / len(queries)

    t1 = time.perf_counter()
    for q in queries:
        for cand in vocab:
            if abs(len(cand) - len(q)) > 2:
                continue
            edit_distance(q, cand, max_dist=2)
    pruned_ms = (time.perf_counter() - t1) * 1000.0 / len(queries)

    return {
        "vocab_size": vocab_size,
        "unpruned_ms": round(unpruned_ms, 2),
        "pruned_ms": round(pruned_ms, 2),
        "speedup": round(unpruned_ms / pruned_ms if pruned_ms > 0 else 0.0, 1),
    }


def format_markdown_report(
    search_rows: List[Dict[str, float]],
    ac_rows: List[Dict[str, float]],
    fuzzy_row: Dict[str, float],
) -> str:
    lines = [
        "# MarkSearch 性能基准测试报告",
        "",
        "运行命令：`python3 experiments/benchmark.py`",
        "",
        "## 实验一：倒排索引 (BM25 + 最小堆 Top-K) vs 暴力线性扫描",
        "",
        "| 文档数 (N) | 建索引耗时 (ms) | 倒排索引平均查询 (ms) | 暴力扫描平均查询 (ms) | 加速比 |",
        "| :---: | :---: | :---: | :---: | :---: |",
    ]
    for r in search_rows:
        lines.append(
            f"| {int(r['n_docs'])} | {r['build_ms']:.2f} | {r['index_ms']:.3f} | {r['linear_ms']:.3f} | **{r['speedup']:.1f}x** |"
        )

    lines += [
        "",
        "## 实验二：Trie 前缀自动补全 vs 线性遍历词表 (Top-8)",
        "",
        "| 词表规模 (V) | Trie 平均耗时 (ms) | 线性扫描平均耗时 (ms) | 加速比 |",
        "| :---: | :---: | :---: | :---: |",
    ]
    for r in ac_rows:
        lines.append(
            f"| {int(r['vocab_size'])} | {r['trie_ms']:.4f} | {r['linear_ms']:.4f} | **{r['speedup']:.1f}x** |"
        )

    lines += [
        "",
        "## 实验三：长度过滤 + 阈值早停剪枝编辑距离 vs 无剪枝编辑距离",
        "",
        f"在词表规模 `V = {int(fuzzy_row['vocab_size'])}`、`max_dist = 2` 下测试单次拼写纠错平均耗时：",
        "",
        "| 方案 | 平均耗时 (ms) | 加速比 |",
        "| :--- | :---: | :---: |",
        f"| 无剪枝 Levenshtein DP | {fuzzy_row['unpruned_ms']:.2f} | 1.0x |",
        f"| 长度过滤 + 行最小值早停剪枝 | {fuzzy_row['pruned_ms']:.2f} | **{fuzzy_row['speedup']:.1f}x** |",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    print("Running Experiment 1: Inverted Index vs Linear Scan...")
    search_rows = benchmark_search()
    print("Running Experiment 2: Trie vs Linear Prefix Scan...")
    ac_rows = benchmark_autocomplete()
    print("Running Experiment 3: Pruned vs Unpruned Edit Distance...")
    fuzzy_row = benchmark_fuzzy()

    report = format_markdown_report(search_rows, ac_rows, fuzzy_row)
    out_path = ROOT / "docs" / "benchmark_results.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(report, encoding="utf-8")

    print("\n" + report)
    print(f"Saved benchmark report to {out_path}")


if __name__ == "__main__":
    main()
