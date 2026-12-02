"""Trie (prefix tree) for real-time query autocompletion.

Complexities (L = word length, P = prefix length, M = nodes in prefix subtree,
K = returned suggestions):
- insert(word):       O(L)
- contains(word):     O(L)
- delete(word):       O(L)
- autocomplete(p, K): O(P + M log K) using a min-heap of size K.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass
class _TrieNode:
    children: Dict[str, "_TrieNode"] = field(default_factory=dict)
    is_end: bool = False
    weight: int = 0


class Trie:
    """Weighted prefix tree supporting insertion, deletion, and Top-K autocomplete."""

    def __init__(self) -> None:
        self._root = _TrieNode()
        self._size = 0

    def __len__(self) -> int:
        return self._size

    def insert(self, word: str, weight: int = 1) -> None:
        """Insert a word or increment its weight by the given positive amount."""
        if not word:
            return
        node = self._root
        for ch in word:
            if ch not in node.children:
                node.children[ch] = _TrieNode()
            node = node.children[ch]
        if not node.is_end:
            node.is_end = True
            self._size += 1
        node.weight += weight

    def set_weight(self, word: str, weight: int) -> None:
        """Insert a word and set its exact weight."""
        if not word:
            return
        node = self._root
        for ch in word:
            if ch not in node.children:
                node.children[ch] = _TrieNode()
            node = node.children[ch]
        if not node.is_end:
            node.is_end = True
            self._size += 1
        node.weight = weight

    def contains(self, word: str) -> bool:
        """Return True if the exact word exists in the Trie."""
        node = self._find_node(word)
        return node is not None and node.is_end

    def get_weight(self, word: str) -> int:
        """Return weight of word if present, else 0."""
        node = self._find_node(word)
        if node is None or not node.is_end:
            return 0
        return node.weight

    def delete(self, word: str) -> bool:
        """Remove a word from the Trie and prune empty branches."""
        if not word:
            return False

        path: List[Tuple[_TrieNode, str]] = []
        node = self._root
        for ch in word:
            if ch not in node.children:
                return False
            path.append((node, ch))
            node = node.children[ch]

        if not node.is_end:
            return False

        node.is_end = False
        node.weight = 0
        self._size -= 1

        # Prune dangling nodes bottom-up
        for parent, ch in reversed(path):
            child = parent.children[ch]
            if not child.is_end and not child.children:
                del parent.children[ch]
            else:
                break
        return True

    def autocomplete(self, prefix: str, limit: int = 8) -> List[Tuple[str, int]]:
        """Return up to `limit` words starting with `prefix`, sorted by (-weight, word)."""
        if not prefix or limit <= 0:
            return []

        start_node = self._find_node(prefix)
        if start_node is None:
            return []

        # Collect all words under start_node via iterative DFS to avoid recursion limit
        # Maintain a min-heap of size `limit` with entries (weight, inverted_tiebreaker, word)
        # Simpler and exact: push (weight, word) with custom top-k selection or collect and nsmallest
        candidates: List[Tuple[int, str]] = []
        stack: List[Tuple[_TrieNode, str]] = [(start_node, prefix)]

        while stack:
            node, current_word = stack.pop()
            if node.is_end:
                candidates.append((-node.weight, current_word))
            for ch, child in node.children.items():
                stack.append((child, current_word + ch))

        top = heapq.nsmallest(limit, candidates)
        return [(word, -neg_weight) for neg_weight, word in top]

    def _find_node(self, prefix: str) -> Optional[_TrieNode]:
        node = self._root
        for ch in prefix:
            node = node.children.get(ch)
            if node is None:
                return None
        return node
