"""
ASQL Port 8501 Main Server — Chat & Knowledge Graph Workstation
Serves the 20:80 Chat-Based Research UI and full JSON REST API.
"""

import asyncio
import json
import logging
import sys
import time
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import parse_qs, urlparse

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
for p in [str(BASE_DIR), str(PROJECT_ROOT)]:
    if p not in sys.path:
        sys.path.insert(0, p)

try:
    from asql_engine import ai_agent, cache_store, db, pipeline, telemetry, vector_db
    from asql_engine.config import PORT_MAIN, WEB_DIR
except ImportError:
    import ai_agent, cache_store, db, pipeline, telemetry, vector_db
    from config import PORT_MAIN, WEB_DIR

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("asql.server")


class MainRequestHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_DIR), **kwargs)

    def _send_json(self, data: Any, status: int = 200):
        body = json.dumps(data, indent=2, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()
        self.wfile.write(body)

    def _send_file(self, content: bytes, filename: str, mime: str = "application/pdf"):
        self.send_response(200)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Content-Disposition", f'attachment; filename="{filename}"')
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(content)

    def do_OPTIONS(self):
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_POST(self):
        url = urlparse(self.path)
        content_len = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(content_len).decode("utf-8") if content_len > 0 else "{}"
        try:
            body = json.loads(raw)
        except Exception:
            body = {}

        # 1. Main Search & Ingestion Pipeline
        if url.path in ("/api/search", "/api/harvest_and_cluster"):
            idea = body.get("idea") or body.get("query", "").strip()
            if not idea:
                self._send_json({"error": "Research topic query required"}, 400)
                return
            logger.info(f"Triggering research ingestion for: {idea[:60]}...")
            try:
                res = asyncio.run(pipeline.run_pipeline(idea))
                self._send_json(res)
            except Exception as e:
                logger.error(f"Search pipeline exception: {e}", exc_info=True)
                self._send_json({"error": f"Search pipeline error: {str(e)}"}, 500)

        # 2. Chat With Master Node Cluster or Single Paper
        elif url.path == "/api/chat_papers":
            session_id = body.get("session_id")
            question = body.get("question", "").strip()
            cluster_id = body.get("cluster_id") or "all"
            paper_id = body.get("paper_id")
            if not session_id or not question:
                self._send_json({"error": "session_id and question required"}, 400)
                return

            db.save_chat_message(session_id, "user", question, cluster_id)
            res = asyncio.run(ai_agent.chat_with_papers(session_id, question, cluster_id, paper_id=paper_id))
            db.save_chat_message(session_id, "assistant", res["answer"], cluster_id)
            self._send_json(res)

        # 3. Vector Search
        elif url.path == "/api/vector_search":
            q = body.get("query", "").strip()
            sess = body.get("session_id")
            threshold = float(body.get("threshold", 0.0))
            top_k = int(body.get("top_k", 20))
            matches = vector_db.search(q, session_id=sess, top_k=top_k, threshold=threshold)
            self._send_json({"query": q, "total_matches": len(matches), "matches": matches})

        # 4. SQL Execution Console
        elif url.path == "/api/sql":
            query = body.get("query", "").strip()
            if not query:
                self._send_json({"error": "Query required"}, 400)
                return
            res = db.execute_sql(query)
            self._send_json(res)

        else:
            self._send_json({"error": "Endpoint not found"}, 404)

    def do_GET(self):
        url = urlparse(self.path)
        params = parse_qs(url.query)

        # Chat History & Past Sessions
        if url.path == "/api/history":
            sessions = db.get_sessions()
            self._send_json({"sessions": sessions})

        # Load specific past session
        elif url.path == "/api/session":
            sess_id = params.get("session_id", [""])[0]
            if not sess_id:
                self._send_json({"error": "session_id parameter required"}, 400)
                return
            graph = db.get_graph_payload(sess_id)
            papers = db.get_papers_with_metrics(sess_id, limit=30)
            clusters = db.get_clusters(sess_id)
            chat_hist = db.get_chat_messages(sess_id)
            self._send_json({
                "session_id": sess_id,
                "clusters": clusters,
                "graph": graph,
                "papers": papers,
                "chat_history": chat_hist
            })

        # Chat History for cluster
        elif url.path == "/api/chat_history":
            sess_id = params.get("session_id", [""])[0]
            cid = params.get("cluster_id", ["all"])[0]
            msgs = db.get_chat_messages(sess_id, cid)
            self._send_json({"messages": msgs})

        # Vector Stats & Export
        elif url.path == "/api/vector_stats":
            stats = vector_db.get_stats()
            self._send_json(stats)

        elif url.path == "/api/vector_export":
            fmt = params.get("format", ["json"])[0]
            data, fname, mime = vector_db.export_embeddings(fmt)
            self._send_file(data.encode("utf-8"), fname, f"{mime}; charset=utf-8")

        # Telemetry
        elif url.path == "/api/telemetry/report":
            rep = telemetry.get_telemetry_report()
            self._send_json(rep)

        # Database Explorer
        elif url.path == "/api/db/tables":
            tables = db.get_all_tables_overview()
            self._send_json({"tables": tables})

        elif url.path == "/api/db/schema":
            tname = params.get("table", ["papers"])[0]
            schema = db.get_table_schema_details(tname)
            self._send_json(schema)

        elif url.path == "/api/db/table_data":
            tname = params.get("table", ["papers"])[0]
            limit = int(params.get("limit", [50])[0])
            offset = int(params.get("offset", [0])[0])
            search = params.get("search", [None])[0]
            data = db.get_table_paginated_rows(tname, limit, offset, search)
            self._send_json(data)

        elif url.path == "/api/db/diagnostics":
            diag = db.get_db_diagnostics()
            self._send_json(diag)

        # Cache & Shell Downloads
        elif url.path == "/api/cache/stats":
            stats = cache_store.get_cache_stats()
            self._send_json(stats)

        elif url.path == "/api/cache/list":
            papers = cache_store.list_cached_papers()
            self._send_json({"cached_papers": papers})

        elif url.path == "/api/cache/download":
            pid = params.get("paper_id", [""])[0]
            data, fname, status = asyncio.run(cache_store.get_or_download_pdf(pid))
            if status == 200 and data:
                self._send_file(data, fname, "application/pdf")
            else:
                self._send_json({"error": "Failed to download paper"}, 404)

        elif url.path == "/api/cache/export":
            sess_id = params.get("session_id", [None])[0]
            fmt = params.get("format", ["json"])[0]
            content, fname, mime = cache_store.export_library(sess_id, fmt)
            self._send_file(content.encode("utf-8"), fname, f"{mime}; charset=utf-8")

        elif url.path == "/api/cache/shell_command":
            pid = params.get("paper_id", [""])[0]
            cmds = cache_store.get_shell_commands(pid, port=PORT_MAIN)
            self._send_json({"paper_id": pid, "commands": cmds})

        else:
            super().do_GET()


def run_main_server(port: int = PORT_MAIN):
    httpd = ThreadingHTTPServer(("127.0.0.1", port), MainRequestHandler)
    print(f"[PORT {port}] ASQL Research Chat Workstation running at: http://127.0.0.1:{port}")
    httpd.serve_forever()


if __name__ == "__main__":
    p = int(sys.argv[1]) if len(sys.argv) > 1 else PORT_MAIN
    run_main_server(p)
