"""Zero-dependency local HTTP server exposing MarkSearch REST API and Web UI."""

from __future__ import annotations

import json
import urllib.parse
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, Tuple

from ..core.engine import MarkSearchEngine

_STATIC_DIR = Path(__file__).resolve().parent / "static"


def _json_response(payload: Any, status: int = HTTPStatus.OK) -> Tuple[int, str, bytes]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    return int(status), "application/json; charset=utf-8", body


def dispatch_request(
    engine: MarkSearchEngine,
    method: str,
    raw_path: str,
) -> Tuple[int, str, bytes]:
    """Pure request dispatcher decoupled from socket I/O for clean testing."""
    parsed = urllib.parse.urlparse(raw_path)
    path = parsed.path
    qs = urllib.parse.parse_qs(parsed.query)

    if method == "GET":
        if path in ("/", "/index.html"):
            index_file = _STATIC_DIR / "index.html"
            if not index_file.exists():
                return _json_response({"error": "Not found"}, HTTPStatus.NOT_FOUND)
            return int(HTTPStatus.OK), "text/html; charset=utf-8", index_file.read_bytes()

        if path == "/api/stats":
            return _json_response(engine.get_stats())

        if path == "/api/tags":
            return _json_response({"tags": engine.list_tags()})

        if path == "/api/docs":
            tag = qs.get("tag", [None])[0]
            return _json_response({"documents": engine.list_documents(tag=tag)})

        if path == "/api/doc":
            doc_id = qs.get("id", [""])[0]
            doc = engine.get_document(doc_id)
            if doc is None:
                return _json_response(
                    {"error": f"Document not found: {doc_id}"},
                    HTTPStatus.NOT_FOUND,
                )
            payload: Dict[str, Any] = {
                "doc_id": doc.doc_id,
                "title": doc.title,
                "tags": doc.tags,
                "word_count": doc.word_count,
                "content": doc.content,
                "out_links": engine.graph.adj.get(doc.doc_id, []),
                "backlinks": engine.graph.rev_adj.get(doc.doc_id, []),
            }
            return _json_response(payload)

        if path == "/api/search":
            q = qs.get("q", [""])[0]
            mode = qs.get("mode", ["or"])[0]
            tag = qs.get("tag", [None])[0] or None
            try:
                top_k = max(1, min(100, int(qs.get("top_k", ["10"])[0])))
            except ValueError:
                top_k = 10
            if mode not in ("or", "and"):
                return _json_response(
                    {"error": "mode must be 'or' or 'and'"},
                    HTTPStatus.BAD_REQUEST,
                )
            resp = engine.search(q, top_k=top_k, mode=mode, tag=tag)
            return _json_response(resp.to_dict())

        if path == "/api/autocomplete":
            prefix = qs.get("prefix", [""])[0]
            try:
                limit = max(1, min(20, int(qs.get("limit", ["8"])[0])))
            except ValueError:
                limit = 8
            return _json_response({"suggestions": engine.autocomplete(prefix, limit=limit)})

        if path == "/api/graph":
            return _json_response(engine.graph.to_dict())

        if path == "/api/graph/path":
            src = qs.get("src", [""])[0]
            dst = qs.get("dst", [""])[0]
            directed = qs.get("directed", ["0"])[0] in ("1", "true", "yes")
            result_path = engine.graph.shortest_path(src, dst, undirected=not directed)
            return _json_response(
                {
                    "source": src,
                    "target": dst,
                    "directed": directed,
                    "path": result_path,
                }
            )

        return _json_response({"error": f"Unknown endpoint: {path}"}, HTTPStatus.NOT_FOUND)

    if method == "POST":
        if path == "/api/reindex":
            if engine.root_dir is None:
                return _json_response(
                    {"error": "No root directory configured"},
                    HTTPStatus.BAD_REQUEST,
                )
            count = engine.index_directory(engine.root_dir)
            return _json_response({"reindexed_docs": count, "stats": engine.get_stats()})
        return _json_response({"error": "Not found"}, HTTPStatus.NOT_FOUND)

    return _json_response({"error": "Method not allowed"}, HTTPStatus.METHOD_NOT_ALLOWED)


def create_handler(engine: MarkSearchEngine):
    """Create a request handler bound to the given MarkSearchEngine instance."""

    class MarkSearchHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            print(f"[HTTP] {self.address_string()} - {format % args}")

        def _handle(self, method: str) -> None:
            status, content_type, body = dispatch_request(engine, method, self.path)
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            self._handle("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._handle("POST")

    return MarkSearchHandler


def run_server(notes_dir: Path, *, host: str = "127.0.0.1", port: int = 8000) -> None:
    """Index `notes_dir` and start the local HTTP server."""
    engine = MarkSearchEngine()
    count = engine.index_directory(notes_dir)
    print(f"Indexed {count} Markdown notes from {engine.root_dir} in {engine.build_time_ms:.2f} ms")
    print(f"MarkSearch Web UI running at http://{host}:{port}/  (Press Ctrl+C to stop)")

    server = ThreadingHTTPServer((host, port), create_handler(engine))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down MarkSearch server...")
    finally:
        server.server_close()
