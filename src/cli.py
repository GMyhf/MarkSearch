"""Command-line interface for MarkSearch."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import List, Optional

from .core.engine import MarkSearchEngine


def _cmd_search(args: argparse.Namespace) -> int:
    engine = MarkSearchEngine()
    engine.index_directory(Path(args.notes_dir))
    resp = engine.search(
        args.query,
        top_k=args.top_k,
        mode=args.mode,
        tag=args.tag,
        fuzzy_fallback=not args.no_fuzzy,
    )

    if args.json:
        print(json.dumps(resp.to_dict(), ensure_ascii=False, indent=2))
        return 0

    print(
        f"Query: {resp.query!r} | Mode: {resp.mode.upper()} | "
        f"Hits: {len(resp.hits)} | Time: {resp.elapsed_ms:.3f} ms"
    )
    print("-" * 72)

    if not resp.hits:
        print("No matching notes found.")
        if resp.suggestions:
            sug_str = ", ".join(
                f"{s.term} (dist={s.distance}, df={s.doc_freq})"
                for s in resp.suggestions
            )
            print(f"Did you mean: {sug_str}")
        return 0

    for rank, hit in enumerate(resp.hits, start=1):
        tags_str = " ".join(f"#{t}" for t in hit.tags) if hit.tags else "(no tags)"
        print(f"{rank}. [{hit.score:.4f}] {hit.title}  ({hit.doc_id})")
        print(f"   Tags: {tags_str} | Matched: {', '.join(hit.matched_terms)}")
        print(f"   {hit.snippet}\n")
    return 0


def _cmd_autocomplete(args: argparse.Namespace) -> int:
    engine = MarkSearchEngine()
    engine.index_directory(Path(args.notes_dir))
    items = engine.autocomplete(args.prefix, limit=args.limit)

    if args.json:
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return 0

    if not items:
        print(f"No completions for prefix {args.prefix!r}.")
        return 0

    print(f"Autocomplete for {args.prefix!r}:")
    for item in items:
        print(f"  - {item['term']} (doc_freq={item['doc_freq']})")
    return 0


def _cmd_graph(args: argparse.Namespace) -> int:
    engine = MarkSearchEngine()
    engine.index_directory(Path(args.notes_dir))
    data = engine.graph.to_dict()

    if args.path:
        src, dst = args.path
        path = engine.graph.shortest_path(src, dst, undirected=not args.directed)
        if args.json:
            print(json.dumps({"source": src, "target": dst, "path": path}, ensure_ascii=False, indent=2))
            return 0
        if path is None:
            print(f"No path found between {src!r} and {dst!r}.")
        else:
            print(" -> ".join(path))
        return 0

    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return 0

    nodes = data["nodes"]
    edges = data["edges"]
    orphans = data["orphans"]
    broken = data["broken_links"]
    components = data["components"]
    cycles = data["cycles"]

    print(
        f"Graph Summary: {len(nodes)} notes, {len(edges)} links, "
        f"{len(components)} components, {len(orphans)} orphans, {len(broken)} broken links"
    )
    print("-" * 72)

    top_nodes = sorted(nodes, key=lambda n: (-n["pagerank"], n["id"]))[:5]
    print("Top Notes by PageRank:")
    for n in top_nodes:
        print(
            f"  - {n['id']} ({n['title']}) | PR={n['pagerank']:.4f} "
            f"| in={n['in_degree']} out={n['out_degree']}"
        )

    if orphans:
        print("\nOrphan Notes (in=0, out=0):")
        for o in orphans:
            print(f"  - {o}")

    if broken:
        print("\nBroken Links:")
        for b in broken:
            print(f"  - {b['source']} -> {b['target']}")

    if cycles:
        print("\nDetected Directed Cycles:")
        for cyc in cycles:
            print("  - " + " -> ".join(cyc + [cyc[0]]))

    return 0


def _cmd_stats(args: argparse.Namespace) -> int:
    engine = MarkSearchEngine()
    engine.index_directory(Path(args.notes_dir))
    stats = engine.get_stats()

    if args.export_index:
        engine.index.save_json(Path(args.export_index))

    if args.json:
        print(json.dumps(stats, ensure_ascii=False, indent=2))
        return 0

    for k, v in stats.items():
        print(f"{k:18s}: {v}")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    from .web.server import run_server

    run_server(Path(args.notes_dir), host=args.host, port=args.port)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="marksearch",
        description="MarkSearch: Local Markdown Full-Text Search & Knowledge Graph Engine",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_search = sub.add_parser("search", help="Search Markdown notes with BM25")
    p_search.add_argument("notes_dir", help="Path to Markdown notes directory")
    p_search.add_argument("query", help="Search query string")
    p_search.add_argument("--mode", choices=["or", "and"], default="or")
    p_search.add_argument("--tag", default=None, help="Filter by tag")
    p_search.add_argument("--top-k", type=int, default=10, help="Max results")
    p_search.add_argument("--no-fuzzy", action="store_true", help="Disable fuzzy suggestions")
    p_search.add_argument("--json", action="store_true", help="Output JSON")
    p_search.set_defaults(func=_cmd_search)

    p_auto = sub.add_parser("autocomplete", help="Prefix autocomplete using Trie")
    p_auto.add_argument("notes_dir", help="Path to Markdown notes directory")
    p_auto.add_argument("prefix", help="Term prefix")
    p_auto.add_argument("--limit", type=int, default=8)
    p_auto.add_argument("--json", action="store_true")
    p_auto.set_defaults(func=_cmd_autocomplete)

    p_graph = sub.add_parser("graph", help="Analyze note link graph")
    p_graph.add_argument("notes_dir", help="Path to Markdown notes directory")
    p_graph.add_argument("--path", nargs=2, metavar=("SRC", "DST"), help="Shortest path between two notes")
    p_graph.add_argument("--directed", action="store_true", help="Use directed edges only for shortest path")
    p_graph.add_argument("--json", action="store_true")
    p_graph.set_defaults(func=_cmd_graph)

    p_stats = sub.add_parser("stats", help="Show index and graph statistics")
    p_stats.add_argument("notes_dir", help="Path to Markdown notes directory")
    p_stats.add_argument("--export-index", default=None, help="Optional JSON path to save index")
    p_stats.add_argument("--json", action="store_true")
    p_stats.set_defaults(func=_cmd_stats)

    p_serve = sub.add_parser("serve", help="Start local web UI server")
    p_serve.add_argument("notes_dir", help="Path to Markdown notes directory")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8000)
    p_serve.set_defaults(func=_cmd_serve)

    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except FileNotFoundError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
