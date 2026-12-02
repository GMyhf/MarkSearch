"""Markdown document parser for extracting metadata, tags, and internal links."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Set, Tuple

_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n?", re.DOTALL)
_CODE_BLOCK_RE = re.compile(r"```.*?```", re.DOTALL)
_INLINE_CODE_RE = re.compile(r"`[^`]+`")
_H1_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
_WIKILINK_RE = re.compile(r"\[\[([^\]|#]+?)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")
_MDLINK_RE = re.compile(r"(?<!!)\[[^\]]+\]\(([^)]+)\)")
_INLINE_TAG_RE = re.compile(r"(?:^|(?<=\s))#([A-Za-z\u4e00-\u9fff][A-Za-z0-9_\-/\u4e00-\u9fff]*)")


@dataclass
class Document:
    """Parsed representation of a single Markdown note."""

    doc_id: str
    title: str
    path: str
    content: str
    plain_text: str
    tags: List[str] = field(default_factory=list)
    out_links: List[str] = field(default_factory=list)
    word_count: int = 0
    modified_time: float = 0.0
    metadata: Dict[str, str] = field(default_factory=dict)

    def to_summary_dict(self) -> Dict[str, object]:
        return {
            "doc_id": self.doc_id,
            "title": self.title,
            "tags": self.tags,
            "out_links": self.out_links,
            "word_count": self.word_count,
        }


def _parse_frontmatter(raw_text: str) -> Tuple[Dict[str, str], List[str], str]:
    """Parse simple YAML-like frontmatter without external dependencies."""
    match = _FRONTMATTER_RE.match(raw_text)
    if not match:
        return {}, [], raw_text

    block = match.group(1)
    body = raw_text[match.end() :]
    meta: Dict[str, str] = {}
    tags: List[str] = []

    for line in block.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        key = key.strip().lower()
        value = value.strip()

        if key == "tags":
            # Support tags: [algo, graph] or tags: algo, graph
            cleaned = value.strip("[]")
            for item in cleaned.split(","):
                t = item.strip().strip("\"'#")
                if t:
                    tags.append(t)
        else:
            meta[key] = value.strip("\"'")

    return meta, tags, body


def _strip_code(text: str) -> str:
    """Remove fenced and inline code so tags/links inside code blocks are ignored."""
    text = _CODE_BLOCK_RE.sub(" ", text)
    text = _INLINE_CODE_RE.sub(" ", text)
    return text


def _extract_links(clean_body: str) -> List[str]:
    """Extract WikiLinks [[Note]] and relative Markdown links [text](note.md)."""
    links: List[str] = []
    seen: Set[str] = set()

    for target in _WIKILINK_RE.findall(clean_body):
        target = target.strip()
        if target and target not in seen:
            seen.add(target)
            links.append(target)

    for raw_href in _MDLINK_RE.findall(clean_body):
        href = raw_href.strip().split()[0]
        if not href:
            continue
        lower = href.lower()
        # Skip external URLs, mailto, and same-file anchors
        if lower.startswith(("http://", "https://", "mailto:", "ftp://", "#")):
            continue
        # Strip anchor part if any
        href = href.split("#", 1)[0].strip()
        if href and href not in seen:
            seen.add(href)
            links.append(href)

    return links


def _extract_inline_tags(clean_body: str) -> List[str]:
    """Extract inline #tags outside code blocks and Markdown headings."""
    tags: List[str] = []
    for line in clean_body.splitlines():
        if line.lstrip().startswith("#"):
            # Skip Markdown heading lines like '# Title' or '## Section'
            if re.match(r"^\s*#{1,6}\s", line):
                continue
        for tag in _INLINE_TAG_RE.findall(line):
            tags.append(tag)
    return tags


def _to_plain_text(body: str) -> str:
    """Create a readable plain-text version of Markdown for snippet generation."""
    text = re.sub(r"```[a-zA-Z0-9_+-]*\n?", "", body)
    text = text.replace("```", "")
    text = re.sub(r"\[\[([^\]|]+)\|([^\]]+)\]\]", r"\2", text)
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text)
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"^[#>\-*+]+\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"[*_~`]", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_markdown_text(
    raw_text: str,
    doc_id: str,
    path: str = "",
    modified_time: float = 0.0,
) -> Document:
    """Parse raw Markdown text into a Document object."""
    meta, fm_tags, body = _parse_frontmatter(raw_text)
    clean_body = _strip_code(body)

    # Determine title: frontmatter title > H1 heading > filename stem
    title = meta.get("title", "").strip()
    if not title:
        h1_match = _H1_RE.search(clean_body)
        if h1_match:
            title = h1_match.group(1).strip()
        else:
            title = Path(doc_id).stem

    # Combine frontmatter tags and inline tags (deduplicated, preserving order)
    all_tags: List[str] = []
    seen_tags: Set[str] = set()
    for tag in fm_tags + _extract_inline_tags(clean_body):
        norm = tag.strip().lower()
        if norm and norm not in seen_tags:
            seen_tags.add(norm)
            all_tags.append(norm)

    out_links = _extract_links(clean_body)
    plain_text = _to_plain_text(body)
    word_count = len(re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]", plain_text))

    return Document(
        doc_id=doc_id,
        title=title,
        path=path,
        content=raw_text,
        plain_text=plain_text,
        tags=all_tags,
        out_links=out_links,
        word_count=word_count,
        modified_time=modified_time,
        metadata=meta,
    )


def parse_markdown_file(file_path: Path, root_dir: Path) -> Document:
    """Read and parse a Markdown file relative to root_dir."""
    rel_id = file_path.relative_to(root_dir).as_posix()
    raw_text = file_path.read_text(encoding="utf-8", errors="replace")
    mtime = os.path.getmtime(file_path)
    return parse_markdown_text(
        raw_text=raw_text,
        doc_id=rel_id,
        path=str(file_path.resolve()),
        modified_time=mtime,
    )
