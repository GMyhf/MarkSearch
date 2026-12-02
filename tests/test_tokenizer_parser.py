"""Unit tests for tokenizer and Markdown parser."""

from __future__ import annotations

import unittest

from src.core.parser import parse_markdown_text
from src.core.tokenizer import tokenize, tokenize_query, tokenize_with_spans


class TestTokenizerAndParser(unittest.TestCase):
    def test_bilingual_tokenization(self) -> None:
        tokens = tokenize("Dijkstra 最短路径 Algorithm")
        self.assertIn("dijkstra", tokens)
        self.assertIn("algorithm", tokens)
        self.assertIn("最", tokens)
        self.assertIn("最短", tokens)
        self.assertIn("路径", tokens)

    def test_empty_and_punctuation_only(self) -> None:
        self.assertEqual(tokenize(""), [])
        self.assertEqual(tokenize("   !!! --- ??? "), [])
        self.assertEqual(tokenize_query("..."), [])
        self.assertEqual(tokenize_with_spans(""), [])

    def test_query_prefers_cjk_bigrams(self) -> None:
        self.assertEqual(tokenize_query("最短路径"), ["最短", "短路", "路径"])
        self.assertEqual(tokenize_query("图"), ["图"])

    def test_parser_frontmatter_tags_and_links(self) -> None:
        raw = """---
title: 测试笔记
tags: [Graph, Search]
---

# 标题被 frontmatter 覆盖

正文包含 #InlineTag 和 [[TargetNote|别名]] 以及 [相对链接](other/doc.md)。
外部链接 [GitHub](https://github.com) 和页内锚点 [节](#section) 不应作为出链。

```python
# 代码里的 #NotATag 和 [[NotALink]] 应该被忽略
```
"""
        doc = parse_markdown_text(raw, doc_id="folder/test.md")
        self.assertEqual(doc.title, "测试笔记")
        self.assertEqual(doc.tags, ["graph", "search", "inlinetag"])
        self.assertEqual(doc.out_links, ["TargetNote", "other/doc.md"])
        self.assertGreater(doc.word_count, 5)

    def test_parser_title_fallbacks(self) -> None:
        doc_h1 = parse_markdown_text("# 仅有一级标题\n\n内容", doc_id="a.md")
        self.assertEqual(doc_h1.title, "仅有一级标题")

        doc_plain = parse_markdown_text("没有标题的纯文本", doc_id="notes/my_note.md")
        self.assertEqual(doc_plain.title, "my_note")


if __name__ == "__main__":
    unittest.main()
