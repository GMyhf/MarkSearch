"""Fuzzy spelling correction using space-optimized Levenshtein edit distance.

Algorithm highlights:
- Classic DP requires O(m * n) space; here we optimize to O(min(m, n)) using
  a rolling 1D array.
- Early-exit pruning: if |m - n| > max_dist or the minimum value of the
  current DP row exceeds max_dist, we abort early and return max_dist + 1.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional


@dataclass(frozen=True)
class CorrectionSuggestion:
    """A candidate spelling correction ranked by edit distance and frequency."""

    term: str
    distance: int
    doc_freq: int


def edit_distance(a: str, b: str, max_dist: Optional[int] = None) -> int:
    """Compute Levenshtein edit distance between strings `a` and `b`.

    If `max_dist` is given and the true distance exceeds `max_dist`, returns
    `max_dist + 1` early to save computation.
    """
    if a == b:
        return 0
    # Ensure `b` is the shorter string for O(min(m, n)) space
    if len(a) < len(b):
        a, b = b, a

    m, n = len(a), len(b)
    if max_dist is not None and (m - n) > max_dist:
        return max_dist + 1
    if n == 0:
        return m

    prev = list(range(n + 1))

    for i in range(1, m + 1):
        curr = [i] + [0] * n
        ch_a = a[i - 1]
        row_min = i

        for j in range(1, n + 1):
            cost = 0 if ch_a == b[j - 1] else 1
            val = min(
                prev[j] + 1,        # deletion
                curr[j - 1] + 1,    # insertion
                prev[j - 1] + cost, # substitution
            )
            curr[j] = val
            if val < row_min:
                row_min = val

        if max_dist is not None and row_min > max_dist:
            return max_dist + 1
        prev = curr

    return prev[n]


def suggest_corrections(
    term: str,
    vocabulary: Iterable[str],
    doc_freqs: Dict[str, int],
    *,
    max_dist: int = 2,
    limit: int = 5,
) -> List[CorrectionSuggestion]:
    """Find closest vocabulary terms within `max_dist` edits of `term`."""
    term = term.strip().lower()
    if not term or limit <= 0 or max_dist < 0:
        return []

    # For very short terms (length <= 2), restrict edit distance to 1 to avoid noise
    effective_max_dist = min(max_dist, 1) if len(term) <= 2 else max_dist
    suggestions: List[CorrectionSuggestion] = []

    for candidate in vocabulary:
        if candidate == term:
            continue
        # Quick length filter before running DP
        if abs(len(candidate) - len(term)) > effective_max_dist:
            continue
        dist = edit_distance(term, candidate, max_dist=effective_max_dist)
        if dist <= effective_max_dist:
            suggestions.append(
                CorrectionSuggestion(
                    term=candidate,
                    distance=dist,
                    doc_freq=doc_freqs.get(candidate, 0),
                )
            )

    suggestions.sort(key=lambda s: (s.distance, -s.doc_freq, s.term))
    return suggestions[:limit]
