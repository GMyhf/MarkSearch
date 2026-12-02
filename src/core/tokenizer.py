"""Zero-dependency bilingual (Chinese + English) tokenizer for Markdown text.

Design choice:
- English/numeric tokens are matched as contiguous ASCII alphanumeric sequences
  (lowercased), keeping common technical identifiers like 'bm25' or 'o_log_n'.
- Chinese (CJK) runs are indexed with both character unigrams and bigrams.
  This avoids external NLP dependencies while supporting both single-character
  and multi-character phrase matching with high recall and precision.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Set

# Match either an ASCII word (letters/digits/underscore) or a contiguous CJK run.
_SEGMENT_RE = re.compile(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]+")
_CJK_RE = re.compile(r"^[\u4e00-\u9fff]+$")

DEFAULT_STOPWORDS: Set[str] = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "by",
    "for",
    "from",
    "in",
    "is",
    "it",
    "of",
    "on",
    "or",
    "that",
    "the",
    "this",
    "to",
    "with",
    "的",
    "了",
    "和",
    "是",
    "在",
    "与",
    "及",
    "对",
}


@dataclass(frozen=True)
class TokenSpan:
    """A normalized token with its character span [start, end) in source text."""

    term: str
    start: int
    end: int


def tokenize_with_spans(
    text: str,
    *,
    remove_stopwords: bool = False,
    include_cjk_bigrams: bool = True,
) -> List[TokenSpan]:
    """Tokenize text into normalized terms with original character offsets.

    Time complexity: O(L) where L is len(text).
    """
    if not text:
        return []

    spans: List[TokenSpan] = []
    for match in _SEGMENT_RE.finditer(text):
        raw = match.group(0)
        base_start = match.start()

        if _CJK_RE.match(raw):
            # Emit unigrams
            for i, ch in enumerate(raw):
                if remove_stopwords and ch in DEFAULT_STOPWORDS:
                    continue
                spans.append(TokenSpan(ch, base_start + i, base_start + i + 1))
            # Emit bigrams for multi-character Chinese phrases
            if include_cjk_bigrams and len(raw) >= 2:
                for i in range(len(raw) - 1):
                    bigram = raw[i : i + 2]
                    spans.append(TokenSpan(bigram, base_start + i, base_start + i + 2))
        else:
            term = raw.lower()
            if remove_stopwords and term in DEFAULT_STOPWORDS:
                continue
            spans.append(TokenSpan(term, base_start, match.end()))

    return spans


def tokenize(
    text: str,
    *,
    remove_stopwords: bool = False,
    include_cjk_bigrams: bool = True,
) -> List[str]:
    """Tokenize text and return a list of normalized terms."""
    return [
        t.term
        for t in tokenize_with_spans(
            text,
            remove_stopwords=remove_stopwords,
            include_cjk_bigrams=include_cjk_bigrams,
        )
    ]


def tokenize_query(text: str, *, remove_stopwords: bool = False) -> List[str]:
    """Tokenize a user query cleanly.

    For multi-character Chinese query segments (length >= 2), prefer bigrams
    over individual unigrams so multi-character queries rank exact phrase matches
    much higher than incidental single-character hits.
    """
    if not text:
        return []

    terms: List[str] = []
    for match in _SEGMENT_RE.finditer(text):
        raw = match.group(0)
        if _CJK_RE.match(raw):
            if len(raw) == 1:
                if not (remove_stopwords and raw in DEFAULT_STOPWORDS):
                    terms.append(raw)
            else:
                for i in range(len(raw) - 1):
                    terms.append(raw[i : i + 2])
        else:
            term = raw.lower()
            if not (remove_stopwords and term in DEFAULT_STOPWORDS):
                terms.append(term)
    return terms
