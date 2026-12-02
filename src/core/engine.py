"""Unified MarkSearchEngine facade integrating index, Trie, fuzzy matching, and graph."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .fuzzy import CorrectionSuggestion, suggest_corrections
from .graph import NoteGraph
from .inverted_index import InvertedIndex, SearchHit, build_snippet
from .parser import Document, parse_markdown_file, parse_markdown_text
from .tokenizer import tokenize, tokenize_query
from .trie import Trie


@dataclass
class SearchResponse:
    """Complete search output including hits, timing, and spelling suggestions."""

    query: str
    mode: str
    tag: Optional[str]
    elapsed_ms: float
    hits: List[SearchHit]
    suggestions: List[CorrectionSuggestion]

    def to_dict(self) -> Dict[str, object]:
        return {
            "query": self.query,
            "mode": self.mode,
            "tag": self.tag,
            "elapsed_ms": round(self.elapsed_ms, 3),
            "total_hits": len(self.hits),
            "hits": [h.to_dict() for h in self.hits],
            "suggestions": [
                {"term": s.term, "distance": s.distance, "doc_freq": s.doc_freq}
                for s in self.suggestions
            ],
        }


class MarkSearchEngine:
    """High-level engine for indexing, searching, and analyzing Markdown note collections."""

    def __init__(self, *, k1: float = 1.5, b: float = 0.75) -> None:
        self.index = InvertedIndex(k1=k1, b=b)
        self.trie = Trie()
        self.graph: NoteGraph = NoteGraph({})
        self.root_dir: Optional[Path] = None
        self.build_time_ms: float = 0.0

    def index_directory(self, root_dir: Path) -> int:
        """Recursively scan and index all .md files under `root_dir`."""
        root = Path(root_dir).resolve()
        if not root.exists() or not root.is_dir():
            raise FileNotFoundError(f"Notes directory not found: {root}")

        t0 = time.perf_counter()
        self.root_dir = root
        self.index = InvertedIndex(k1=self.index.k1, b=self.index.b)
        self.trie = Trie()

        md_files = sorted(
            p
            for p in root.rglob("*.md")
            if p.is_file() and not any(part.startswith(".") for part in p.relative_to(root).parts)
        )

        for file_path in md_files:
            doc = parse_markdown_file(file_path, root)
            self.index.add_document(doc)

        self._rebuild_aux_structures()
        self.build_time_ms = (time.perf_counter() - t0) * 1000.0
        return len(md_files)

    def add_markdown_text(self, doc_id: str, raw_text: str) -> Document:
        """Index a Markdown document directly from an in-memory string."""
        doc = parse_markdown_text(raw_text=raw_text, doc_id=doc_id)
        self.index.add_document(doc)
        self._rebuild_aux_structures()
        return doc

    def remove_document(self, doc_id: str) -> bool:
        """Remove a document and synchronize auxiliary structures."""
        removed = self.index.remove_document(doc_id)
        if removed:
            self._rebuild_aux_structures()
        return removed

    def _rebuild_aux_structures(self) -> None:
        self.trie = Trie()
        for term, doc_map in self.index.postings.items():
            # Skip single CJK characters from autocomplete if desired? Keep all terms weighted by df.
            self.trie.set_weight(term, len(doc_map))
        self.graph = NoteGraph(self.index.documents)

    def search(
        self,
        query: str,
        *,
        top_k: int = 10,
        mode: str = "or",
        tag: Optional[str] = None,
        fuzzy_fallback: bool = True,
        use_heap: bool = True,
    ) -> SearchResponse:
        """Run BM25 inverted-index search with optional fuzzy spelling suggestions."""
        t0 = time.perf_counter()
        hits = self.index.search(
            query,
            top_k=top_k,
            mode=mode,
            tag=tag,
            use_heap=use_heap,
        )

        suggestions: List[CorrectionSuggestion] = []
        if fuzzy_fallback and not hits and query and query.strip():
            query_terms = tokenize_query(query)
            doc_freqs = self.index.doc_frequencies()
            vocab = list(doc_freqs.keys())
            seen: set[str] = set()
            for qterm in query_terms:
                if qterm in doc_freqs:
                    continue
                for s in suggest_corrections(qterm, vocab, doc_freqs, max_dist=2, limit=5):
                    if s.term not in seen:
                        seen.add(s.term)
                        suggestions.append(s)
            suggestions.sort(key=lambda s: (s.distance, -s.doc_freq, s.term))
            suggestions = suggestions[:5]

        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        return SearchResponse(
            query=query,
            mode=mode,
            tag=tag,
            elapsed_ms=elapsed_ms,
            hits=hits,
            suggestions=suggestions,
        )

    def linear_scan_search(
        self,
        query: str,
        *,
        top_k: int = 10,
        mode: str = "or",
        tag: Optional[str] = None,
    ) -> List[SearchHit]:
        """Brute-force O(N * L) linear scan baseline for verification and benchmarking.

        Computes the exact same BM25 formula without using the inverted index.
        """
        if top_k <= 0 or not query or not query.strip() or self.index.num_docs == 0:
            return []

        query_terms = list(dict.fromkeys(tokenize_query(query)))
        if not query_terms:
            return []

        normalized_tag = tag.strip().lower() if tag else None
        mode = mode.lower()
        n_docs = self.index.num_docs
        avgdl = self.index.avg_doc_len or 1.0

        # Pass 1: tokenize every document and count term frequencies + document frequencies
        doc_term_tfs: Dict[str, Dict[str, Tuple[int, int]]] = {}
        df_counts: Dict[str, int] = {t: 0 for t in query_terms}

        for doc_id, doc in self.index.documents.items():
            body_tokens = tokenize(doc.plain_text) + tokenize(" ".join(doc.tags))
            title_tokens = tokenize(doc.title)

            body_counts: Dict[str, int] = {}
            for tok in body_tokens:
                if tok in df_counts:
                    body_counts[tok] = body_counts.get(tok, 0) + 1

            title_counts: Dict[str, int] = {}
            for tok in title_tokens:
                if tok in df_counts:
                    title_counts[tok] = title_counts.get(tok, 0) + 1

            per_doc: Dict[str, Tuple[int, int]] = {}
            for t in query_terms:
                tf = body_counts.get(t, 0)
                t_tf = title_counts.get(t, 0)
                if tf > 0 or t_tf > 0:
                    df_counts[t] += 1
                    per_doc[t] = (tf, t_tf)
            doc_term_tfs[doc_id] = per_doc

        # Pass 2: score documents
        scored: List[Tuple[str, float, List[str]]] = []
        for doc_id, doc in self.index.documents.items():
            if normalized_tag and normalized_tag not in doc.tags:
                continue
            per_doc = doc_term_tfs[doc_id]
            if mode == "and" and len(per_doc) < len(query_terms):
                continue
            if not per_doc:
                continue

            dl = self.index.doc_lengths[doc_id]
            total_score = 0.0
            matched: List[str] = []
            for t in query_terms:
                if t not in per_doc:
                    continue
                tf, t_tf = per_doc[t]
                df = df_counts[t]
                idf = math.log(((n_docs - df + 0.5) / (df + 0.5)) + 1.0)
                eff_tf = tf + self.index.title_boost * t_tf
                denom = eff_tf + self.index.k1 * (1.0 - self.index.b + self.index.b * (dl / avgdl))
                total_score += idf * (eff_tf * (self.index.k1 + 1.0)) / denom
                matched.append(t)
            scored.append((doc_id, total_score, matched))

        scored.sort(key=lambda item: (-item[1], item[0]))
        hits: List[SearchHit] = []
        for doc_id, score, matched in scored[:top_k]:
            doc = self.index.documents[doc_id]
            snippet, snippet_html = build_snippet(doc.plain_text, matched)
            hits.append(
                SearchHit(
                    doc_id=doc_id,
                    title=doc.title,
                    score=score,
                    matched_terms=matched,
                    tags=list(doc.tags),
                    snippet=snippet,
                    snippet_html=snippet_html,
                )
            )
        return hits

    def autocomplete(self, prefix: str, *, limit: int = 8) -> List[Dict[str, object]]:
        """Prefix autocomplete backed by Trie."""
        norm = prefix.strip().lower()
        if not norm:
            return []
        items = self.trie.autocomplete(norm, limit=limit)
        return [{"term": term, "doc_freq": weight} for term, weight in items]

    def get_document(self, doc_id: str) -> Optional[Document]:
        return self.index.documents.get(doc_id)

    def list_documents(self, *, tag: Optional[str] = None) -> List[Dict[str, object]]:
        norm_tag = tag.strip().lower() if tag else None
        docs = []
        for doc_id in sorted(self.index.documents):
            doc = self.index.documents[doc_id]
            if norm_tag and norm_tag not in doc.tags:
                continue
            docs.append(doc.to_summary_dict())
        return docs

    def list_tags(self) -> List[Dict[str, object]]:
        counts: Dict[str, int] = {}
        for doc in self.index.documents.values():
            for t in doc.tags:
                counts[t] = counts.get(t, 0) + 1
        return [
            {"tag": tag, "count": cnt}
            for tag, cnt in sorted(counts.items(), key=lambda x: (-x[1], x[0]))
        ]

    def get_stats(self) -> Dict[str, object]:
        graph_data = self.graph.to_dict()
        return {
            "root_dir": str(self.root_dir) if self.root_dir else "",
            "num_docs": self.index.num_docs,
            "vocabulary_size": self.index.vocabulary_size,
            "avg_doc_len": round(self.index.avg_doc_len, 2),
            "build_time_ms": round(self.build_time_ms, 2),
            "num_edges": len(graph_data["edges"]),
            "num_orphans": len(graph_data["orphans"]),
            "num_broken_links": len(graph_data["broken_links"]),
            "num_components": len(graph_data["components"]),
        }
