"""
ASQL System Configuration
Shared paths, ports, and model configurations.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = BASE_DIR.parent
SRC_DIR = PROJECT_ROOT / "src"

# Database & Cache Paths
DB_PATH = BASE_DIR / "research.db"
CACHE_DIR = BASE_DIR / "cache_store"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

# Web & Dashboard Paths
WEB_DIR = BASE_DIR / "web"
DASHBOARDS_DIR = BASE_DIR / "dashboards"
DASHBOARDS_DIR.mkdir(parents=True, exist_ok=True)

# Dedicated Network Ports
PORT_MAIN = 8501      # Main Research Chat & Knowledge Graph
PORT_GRAFANA = 8502   # API & Prompt Observability Dashboard
PORT_VECTORDB = 8503  # Vector Database & Embeddings Dashboard
PORT_DATABASE = 8504  # Relational Database Engine Dashboard

# Groq LLM Configuration — Multi-Key Load Balanced Allocation
# Key 1 & Key 2: 50/50 token split for paper summarization & extraction.
# Always supply credentials through environment variables — never commit secrets.
SUMMARY_API_KEYS = [
    os.environ.get("GROQ_API_KEY", ""),
    os.environ.get("GROQ_API_KEY_2", ""),
]
GROQ_API_KEY = SUMMARY_API_KEYS[0]

# Dedicated API Key for Chat With Paper or Master Node
CHAT_API_KEY = os.environ.get("GROQ_CHAT_KEY", "")

GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "openai/gpt-oss-120b"
FAST_MODEL = "openai/gpt-oss-20b"

# Vector Configuration
VECTOR_DIM = 384

