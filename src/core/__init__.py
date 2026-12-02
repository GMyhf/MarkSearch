"""Core data structures and algorithms for MarkSearch."""

from .engine import MarkSearchEngine
from .fuzzy import edit_distance, suggest_corrections
from .graph import NoteGraph
from .inverted_index import InvertedIndex, SearchHit
from .parser import Document, parse_markdown_file
from .tokenizer import tokenize, tokenize_with_spans
from .trie import Trie

__all__ = [
    "Document",
    "InvertedIndex",
    "MarkSearchEngine",
    "NoteGraph",
    "SearchHit",
    "Trie",
    "edit_distance",
    "parse_markdown_file",
    "suggest_corrections",
    "tokenize",
    "tokenize_with_spans",
]
