"""Unit tests for Trie autocomplete and Levenshtein fuzzy matching."""

from __future__ import annotations

import unittest

from src.core.fuzzy import edit_distance, suggest_corrections
from src.core.trie import Trie


def _naive_edit_distance(a: str, b: str) -> int:
    """Standard O(m*n) 2D DP reference implementation for cross-checking."""
    m, n = len(a), len(b)
    dp = [[0] * (n + 1) for _ in range(m + 1)]
    for i in range(m + 1):
        dp[i][0] = i
    for j in range(n + 1):
        dp[0][j] = j
    for i in range(1, m + 1):
        for j in range(1, n + 1):
            cost = 0 if a[i - 1] == b[j - 1] else 1
            dp[i][j] = min(dp[i - 1][j] + 1, dp[i][j - 1] + 1, dp[i - 1][j - 1] + cost)
    return dp[m][n]


class TestTrie(unittest.TestCase):
    def test_insert_contains_delete_and_prune(self) -> None:
        trie = Trie()
        trie.insert("graph", weight=3)
        trie.insert("greedy", weight=1)
        trie.insert("grid", weight=2)
        self.assertEqual(len(trie), 3)
        self.assertTrue(trie.contains("graph"))
        self.assertFalse(trie.contains("gra"))

        self.assertEqual(
            trie.autocomplete("gr", limit=2),
            [("graph", 3), ("grid", 2)],
        )

        self.assertTrue(trie.delete("graph"))
        self.assertFalse(trie.contains("graph"))
        self.assertEqual(len(trie), 2)
        self.assertFalse(trie.delete("nonexistent"))

    def test_autocomplete_edge_cases(self) -> None:
        trie = Trie()
        trie.insert("dijkstra", weight=5)
        self.assertEqual(trie.autocomplete("", limit=5), [])
        self.assertEqual(trie.autocomplete("zzz", limit=5), [])
        self.assertEqual(trie.autocomplete("dij", limit=0), [])


class TestFuzzyMatching(unittest.TestCase):
    def test_edit_distance_matches_2d_dp_reference(self) -> None:
        pairs = [
            ("", ""),
            ("", "abc"),
            ("abc", ""),
            ("kitten", "sitting"),
            ("dijkstra", "dijktra"),
            ("algorithm", "algoritm"),
            ("最短路径", "最短路"),
            ("same", "same"),
        ]
        for a, b in pairs:
            expected = _naive_edit_distance(a, b)
            self.assertEqual(edit_distance(a, b), expected)
            self.assertEqual(edit_distance(b, a), expected)

    def test_edit_distance_max_dist_pruning(self) -> None:
        self.assertEqual(edit_distance("dijkstra", "dijktra", max_dist=2), 1)
        self.assertGreater(edit_distance("dijkstra", "zzzzzzzz", max_dist=2), 2)
        self.assertGreater(edit_distance("a", "abcdef", max_dist=2), 2)

    def test_suggest_corrections_ranking(self) -> None:
        vocab = ["dijkstra", "disjoint", "binary", "digraph"]
        freqs = {"dijkstra": 5, "disjoint": 2, "binary": 10, "digraph": 1}
        sugs = suggest_corrections("dijktra", vocab, freqs, max_dist=2, limit=3)
        self.assertTrue(len(sugs) >= 1)
        self.assertEqual(sugs[0].term, "dijkstra")
        self.assertEqual(sugs[0].distance, 1)


if __name__ == "__main__":
    unittest.main()
