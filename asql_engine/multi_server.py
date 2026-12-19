"""
ASQL Unified Multi-Server Runner
Launches all 4 dedicated ports simultaneously:
- Port 8501: Main Research Chat & Knowledge Graph Workstation
- Port 8502: Grafana-Style API & Prompt Observability Dashboard
- Port 8503: 384-D Vector Database & Cosine Index Dashboard
- Port 8504: Relational Database Engine & Schema Explorer Dashboard
"""

import logging
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
for p in [str(BASE_DIR), str(PROJECT_ROOT)]:
    if p not in sys.path:
        sys.path.insert(0, p)

try:
    from asql_engine import db
    from asql_engine.config import DASHBOARDS_DIR, PORT_DATABASE, PORT_GRAFANA, PORT_MAIN, PORT_VECTORDB, WEB_DIR
    from asql_engine.server import MainRequestHandler
except ImportError:
    import db
    from config import DASHBOARDS_DIR, PORT_DATABASE, PORT_GRAFANA, PORT_MAIN, PORT_VECTORDB, WEB_DIR
    from server import MainRequestHandler

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("asql.multiserver")


class FileServerHandler(SimpleHTTPRequestHandler):
    """Serves a specific target html file on root request."""
    target_file = "index.html"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(DASHBOARDS_DIR), **kwargs)

    def do_GET(self):
        if self.path in ("/", ""):
            self.path = f"/{self.target_file}"
        super().do_GET()


def make_dashboard_handler(filename: str):
    class CustomHandler(FileServerHandler):
        target_file = filename
    return CustomHandler


def start_server_thread(port: int, handler_class, name: str):
    server = ThreadingHTTPServer(("127.0.0.1", port), handler_class)
    print(f" [ONLINE] {name.ljust(24)} -> http://127.0.0.1:{port}")
    server.serve_forever()


def run_all_servers():
    print("\n" + "=" * 65)
    print(" ASQL RESEARCH INTELLIGENCE WORKSTATION — MULTI-PORT MESH")
    print("=" * 65)

    db.init_database()

    servers = [
        (PORT_MAIN, MainRequestHandler, "Main Chat & Knowledge Graph"),
        (PORT_GRAFANA, make_dashboard_handler("grafana_app.html"), "Grafana Telemetry Dashboard"),
        (PORT_VECTORDB, make_dashboard_handler("vectordb_app.html"), "Vector DB & Embeddings"),
        (PORT_DATABASE, make_dashboard_handler("db_app.html"), "Relational Database Engine"),
    ]

    threads = []
    for port, handler, label in servers:
        t = threading.Thread(target=start_server_thread, args=(port, handler, label), daemon=True)
        t.start()
        threads.append(t)

    print("=" * 65)
    print(" Access Main Chat Workstation: http://127.0.0.1:8501")
    print(" Press Ctrl+C in terminal to stop all servers.\n")

    try:
        for t in threads:
            t.join()
    except KeyboardInterrupt:
        print("\nStopping all ASQL servers. Done.")


if __name__ == "__main__":
    run_all_servers()

