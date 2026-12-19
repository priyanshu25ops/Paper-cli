<div align="center">

# PaperCli

### Research Intelligence Workstation

**25+ keyless academic sources · concurrent fan-out harvesting · 384-D vector search · 15-metric quality ranking · live LLM synthesis · 4-port observability mesh**

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/python-3.11%2B-3776AB?logo=python&logoColor=white">
  <img alt="License" src="https://img.shields.io/badge/license-MIT-10b981">
  <img alt="Sources" src="https://img.shields.io/badge/sources-25%2B-00e5ff">
  <img alt="Vector DB" src="https://img.shields.io/badge/vectors-384--D-8b5cf6">
  <img alt="Storage" src="https://img.shields.io/badge/storage-SQLite-003B57?logo=sqlite&logoColor=white">
  <img alt="API" src="https://img.shields.io/badge/API-REST-f59e0b">
</p>

</div>

---

PaperCli is a single Python repository that ships **two products** that share one data model:

1. **`paper-cli`** — a zero-auth command-line tool that searches, downloads, and reads papers across **25+ keyless academic sources** (ArXiv, PubMed, Semantic Scholar, CrossRef, OpenAlex, DBLP, bioRxiv, Europe PMC, IACR, SSRN, Zenodo, and more).
2. **`asql_engine`** — a full **Research Intelligence Backend**: a concurrent harvester, a domain-clustering LLM agent, a **384-dimensional vector index**, a **15-metric academic quality engine**, a **multi-stage hybrid ranker**, and four live dashboards for chat, vectors, SQL, and telemetry.

Point the backend at a research idea and it returns a **ranked, clustered, and semantically indexed knowledge graph** of the literature — complete with per-paper method extraction, numeric results, limitations, and an interactive *chat-with-your-papers* copilot.

Everything runs locally. No cloud account, no managed vector service, no external database.

---

## Table of Contents

- [Why PaperCli](#why-papercli)
- [Architecture](#architecture)
- [Product 1 — `paper-cli` (CLI)](#product-1--paper-cli-cli)
  - [Installation](#installation)
  - [Usage](#usage)
  - [Supported Sources](#supported-sources-25)
- [Product 2 — `asql_engine` (Backend)](#product-2--asql_engine-backend)
  - [1. Fan-Out Harvester](#1-fan-out-harvester)
  - [2. LLM Research Agent](#2-llm-research-agent)
  - [3. 384-D Vector Database](#3-384-d-vector-database)
  - [4. 15-Metric Quality Engine](#4-15-metric-quality-engine)
  - [5. Multi-Stage Hybrid Ranker](#5-multi-stage-hybrid-ranker)
  - [6. Telemetry & Observability](#6-telemetry--observability)
  - [7. PDF Cache & Shell Downloader](#7-pdf-cache--shell-downloader)
  - [REST API Reference](#rest-api-reference)
  - [The 4-Port Dashboard Mesh](#the-4-port-dashboard-mesh)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Project Structure](#project-structure)
- [Docker](#docker)
- [Testing](#testing)
- [Tech Stack](#tech-stack)
- [License](#license)

---

## Why PaperCli

Most literature tools hand back a flat list of links. PaperCli gives you a **research intelligence pipeline**:

| Capability | PaperCli |
|---|---|
| Sources aggregated | **25+** (keyless, no accounts) |
| Parallel fan-out harvest | OpenAlex · ArXiv · Europe PMC (concurrent) |
| Semantic index | **384-D** dense vectors, L2-normalized |
| Ranking signals | **15** weighted academic metrics |
| Hybrid ranking | Reciprocal Rank Fusion **+** composite quality |
| LLM synthesis | Domain clustering, method/claim extraction, chat-with-papers |
| Observability | API latency, P95, error rate, token spend |
| Data layer | Pure SQLite — portable, zero-ops, single file |

Everything persists to one SQLite file, so you can copy, inspect, or ship the entire dataset as an artifact.

---

## Architecture

```
                    ┌───────────────────────────────────────────────┐
                    │            PORT 8501 — Main API + Chat UI      │
                    │        (asql_engine/server.py, ThreadingHTTP)  │
                    └───────────────┬───────────────────────────────┘
                                    │  POST /api/search
                                    ▼
   ┌──────────────────────────────────────────────────────────────────────┐
   │                     PIPELINE ORCHESTRATOR (pipeline.py)               │
   │                                                                      │
   │  1. Harvest ──► 2. Cluster ──► 3. Vector-index ──► 4. Score ──► 5.   │
   │     (harvester)   (ai_agent)     (vector_db)     (metrics)    Rank   │
   │        │              │              │              │          │     │
   │        ▼              ▼              ▼              ▼          ▼     │
   │   OpenAlex       Groq LLM      384-D cosine   15 metrics    RRF +    │
   │   ArXiv          gpt-oss-120b  unit sphere    composite     quality  │
   │   Europe PMC                  in-memory cache score         blend    │
   │                                                                      │
   │  6. Pointwise extraction (methods / numeric results / gaps)          │
   └───────────────┬──────────────────────────────────────────────────────┘
                   │
                   ▼
        ┌──────────────────────────┐        ┌───────────────────────────┐
        │   SQLite Relational Core │        │  Telemetry & Audit Logs   │
        │   (db.py, schema.sql)    │        │  (telemetry.py)           │
        │   11 tables, auto-migrate│        │  api_audit · prompt_audit │
        └──────────────────────────┘        └───────────────────────────┘
                   │
     ┌─────────────┼───────────────┬────────────────────┐
     ▼             ▼               ▼                    ▼
 PORT 8502     PORT 8503       PORT 8504
 Grafana       Vector DB       Relational DB
 Observability Dashboard       Explorer
```

---

## Product 1 — `paper-cli` (CLI)

A dependency-light, terminal-first tool for paper discovery across 25+ backends. Every source is queried **in parallel** with per-source timeouts, then results are de-duplicated by DOI/title.

### Installation

```bash
pip install -e .
```

### Usage

```bash
paper-cli search "transformer architectures" -n 5
paper-cli search "CRISPR" -s pubmed,biorxiv,europepmc
paper-cli download arxiv 2401.12345
paper-cli read arxiv 2401.12345
paper-cli sources
```

Both `paper-cli` and `paper-search` entry points are installed.

### Supported Sources (25+)

ArXiv · PubMed · PubMed Central · Semantic Scholar · CrossRef · OpenAlex · DBLP · Google Scholar · bioRxiv · medRxiv · Europe PMC · HuggingFace · PapersWithCode · HAL · DOAJ · Zenodo · OpenAIRE · INSPIRE-HEP · IACR · CiteSeerX · SSRN · BASE · ChemRxiv · Sci-Hub.

Sources are implemented as adapters under [`src/paper_cli/sources/`](src/paper_cli/sources) and exposed through a single aggregator in [`src/paper_cli/sources/unified.py`](src/paper_cli/sources/unified.py).

---

## Product 2 — `asql_engine` (Backend)

The backend lives in [`asql_engine/`](asql_engine) and is intentionally dependency-light and **single-node operable**.

### 1. Fan-Out Harvester

[`asql_engine/harvester.py`](asql_engine/harvester.py) fires **concurrent async requests** at three major academic backends and normalizes everything into a single paper schema:

- **OpenAlex** — `abstract_inverted_index` reconstruction, open-access PDF resolution, citation counts.
- **ArXiv** — Atom feed parsing, author extraction, direct PDF link discovery.
- **Europe PMC** — biomedical metadata, journal titles, `citedByCount`.

Every network hop is instrumented and emits a telemetry record (latency, HTTP status, payload size). A deterministic **seed synthesizer** guarantees a populated UI even when the network is offline, so demos never fall over.

### 2. LLM Research Agent

[`asql_engine/ai_agent.py`](asql_engine/ai_agent.py) turns raw abstracts into structured research intelligence on Groq's `gpt-oss-120b` / `gpt-oss-20b`:

- **Domain clustering** — groups 35+ papers into 5–6 coherent sub-fields with names, descriptions, and keywords.
- **Pointwise extraction** — for each top paper: *methods used*, *numeric results claimed*, *datasets*, *limitations*, and *what to do next*.
- **Chat-with-papers** — a grounded copilot that cites papers by key and quotes exact numbers, scoped either to a single paper or a whole domain cluster.

The agent is **fault-tolerant by design**: multi-key round-robin load balancing with automatic **429 failover**, plus deterministic rule-based fallbacks on every prompt, so a rate-limited or unreachable model degrades gracefully instead of crashing the pipeline.

### 3. 384-D Vector Database

[`asql_engine/vector_db.py`](asql_engine/vector_db.py) is a self-contained dense retrieval engine:

- Deterministic **384-dimensional** embeddings via multi-seed feature hashing with TF weighting and L2 unit normalization.
- **In-memory numpy matrix cache** warmed at boot → sub-millisecond cosine scans.
- Persists vectors as `float32` BLOBs in SQLite, with session scoping, similarity thresholds, `top_k` retrieval, and JSON/CSV export.
- Distance and cosine scores surfaced per match, sorted for instant ranking.

### 4. 15-Metric Quality Engine

[`asql_engine/metrics.py`](asql_engine/metrics.py) scores every paper across four pillars — no vibes, just defensible signals:

| # | Metric | Pillar |
|---|--------|--------|
| 1 | Peer-Review Tier | Authority |
| 2 | Citation Count | Authority |
| 3 | Citation Velocity (cites/yr) | Authority |
| 4 | Author Authority | Authority |
| 5 | Code Available | Reproducibility |
| 6 | Dataset Available | Reproducibility |
| 7 | Version Maturity (v1→v4+) | Reproducibility |
| 8 | Open Access | Reproducibility |
| 9 | Title Lexical Match | Relevance |
| 10 | Semantic Similarity (384-D cosine) | Relevance |
| 11 | Category Fit | Relevance |
| 12 | Domain Keyword Density | Relevance |
| 13 | Empirical Rigor | Novelty & Rigor |
| 14 | Cross-Domain Breadth | Novelty & Rigor |
| 15 | Recency Score (exp decay) | Novelty & Rigor |

### 5. Multi-Stage Hybrid Ranker

[`asql_engine/ranking.sql`](asql_engine/ranking.sql) blends lexical rank and semantic rank through **Reciprocal Rank Fusion (k=60)**, then fuses it 50/50 with the composite quality score inside SQLite window functions:

```
blended = (Σ 1/(60 + rank)) × 50  +  composite_quality × 50
```

The ranking runs entirely in the database engine, so results are reproducible and inspectable with plain SQL.

### 6. Telemetry & Observability

[`asql_engine/telemetry.py`](asql_engine/telemetry.py) records two audit streams:

- **API audit** — provider, endpoint, status, latency (P95 included), payload size.
- **Prompt audit** — prompt name, model, prompt/completion tokens, estimated USD cost, latency, previews.

Both are aggregated into live panels on the Grafana-style dashboard (Port 8502).

### 7. PDF Cache & Shell Downloader

[`asql_engine/cache_store.py`](asql_engine/cache_store.py) adds an on-disk cache with hit tracking, plus on-demand download and **copy-paste shell commands** (Bash `curl`, PowerShell `Invoke-WebRequest`, `wget`) for pulling any paper straight from the terminal.

### REST API Reference

Every capability is exposed as JSON over HTTP on **Port 8501** (CORS enabled):

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/search` | Run the full harvest → cluster → index → rank pipeline |
| `POST` | `/api/harvest_and_cluster` | Alias of `/api/search` |
| `POST` | `/api/chat_papers` | Chat with a paper or a domain cluster |
| `POST` | `/api/vector_search` | Semantic vector search with threshold + top-k |
| `POST` | `/api/sql` | Execute arbitrary SQL against the live database |
| `GET` | `/api/history` | List past research sessions |
| `GET` | `/api/session` | Full session payload (graph + papers + chat) |
| `GET` | `/api/chat_history` | Chat transcript for a cluster |
| `GET` | `/api/vector_stats` | Vector DB statistics |
| `GET` | `/api/vector_export` | Export embeddings (JSON/CSV) |
| `GET` | `/api/telemetry/report` | Aggregated observability report |
| `GET` | `/api/db/tables` | All tables + row counts |
| `GET` | `/api/db/schema` | Table schema, indexes, foreign keys |
| `GET` | `/api/db/table_data` | Paginated table browser with search |
| `GET` | `/api/db/diagnostics` | SQLite engine diagnostics |
| `GET` | `/api/cache/stats` | Cache hit ratio, disk usage |
| `GET` | `/api/cache/list` | Cached papers |
| `GET` | `/api/cache/download` | Download a paper PDF |
| `GET` | `/api/cache/export` | Export library (JSON/CSV/BibTeX) |
| `GET` | `/api/cache/shell_command` | Ready-to-paste shell download commands |

### The 4-Port Dashboard Mesh

[`asql_engine/multi_server.py`](asql_engine/multi_server.py) boots all four services from one command:

| Port | Service | What you get |
|------|---------|--------------|
| **8501** | Main Chat & Knowledge Graph | 20:80 chat workstation, force-directed paper graph, cluster drill-down, chat-with-papers |
| **8502** | Grafana Observability | API latency/throughput, error rate, token spend, recent prompts |
| **8503** | Vector DB & Embeddings | Live vector search, stats, JSON/CSV export |
| **8504** | Relational DB Explorer | Table browser, PRAGMA schema inspector, SQL terminal |

---

## Quick Start

```bash
# 1. Install the CLI
pip install -e .

# 2. Install the backend runtime dependencies
pip install numpy httpx

# 3. (Optional) enable LLM synthesis
export GROQ_API_KEY="your-key-here"
export GROQ_CHAT_KEY="your-chat-key-here"

# 4. Launch the full backend mesh
python asql_engine/multi_server.py
# → http://127.0.0.1:8501  (chat)  8502 (telemetry)  8503 (vectors)  8504 (SQL)
```

Or run just the main API server:

```bash
python asql_engine/server.py 8501
```

The database, cache, and vector index are created automatically on first run.

---

## Configuration

PaperCli is **zero-config by default**. All credentials are read from the environment — none are committed:

| Variable | Purpose |
|----------|---------|
| `GROQ_API_KEY` | Primary key for clustering & paper analysis |
| `GROQ_API_KEY_2` | Secondary key (50/50 round-robin + 429 failover) |
| `GROQ_CHAT_KEY` | Dedicated key for the chat-with-papers agent |
| `PAPER_CLI_STORAGE` | Download directory for the CLI (default `~/.paper-cli/papers`) |
| `PAPER_CLI_GOOGLE_SCHOLAR_PROXY_URL` | Optional proxy to smooth Google Scholar rate limits |

---

## Project Structure

```
.
├── asql_engine/                 # Research Intelligence Backend
│   ├── config.py                #   paths, ports, model config
│   ├── harvester.py             #   concurrent multi-source harvester
│   ├── ai_agent.py              #   Groq clustering / extraction / chat
│   ├── vector_db.py             #   384-D vector engine
│   ├── metrics.py               #   15-metric quality engine
│   ├── db.py                    #   SQLite core + auto-migration
│   ├── ranking.sql              #   RRF + composite hybrid ranker
│   ├── schema.sql               #   relational schema
│   ├── telemetry.py             #   API + prompt audit logs
│   ├── cache_store.py           #   PDF cache & shell downloader
│   ├── pipeline.py              #   end-to-end orchestrator
│   ├── server.py                #   REST API (Port 8501)
│   ├── multi_server.py          #   4-port mesh launcher
│   ├── web/                     #   main chat + knowledge-graph UI
│   └── dashboards/              #   grafana / vector / db dashboards
├── src/paper_cli/               # CLI package
│   ├── cli.py                   #   argparse entrypoint
│   ├── paper.py                 #   Paper model
│   └── sources/                 #   25+ source adapters
├── tests/                       # smoke tests
├── pyproject.toml
└── Dockerfile
```

---

## Docker

```bash
docker build -t paper-cli .
docker run --rm paper-cli search "graph neural networks" -n 3
```

---

## Testing

```bash
pip install -e ".[dev]"
pytest
```

The smoke suite imports every source adapter and exercises each one's primary search entry point, plus the unified aggregator.

---

## Tech Stack

| Layer | Choice |
|-------|--------|
| Language | Python 3.11+ |
| HTTP | `httpx`, `requests` |
| Parsing | `beautifulsoup4`, `xml.etree` |
| PDF | `PyPDF2`, `pymupdf4llm` |
| Storage | SQLite 3 (relational + BLOB vectors) |
| Vectors | `numpy` (384-D, cosine) |
| LLM | Groq `gpt-oss-120b` / `gpt-oss-20b` |
| Front-end | Vanilla HTML/CSS/JS, Vis.js Network |

---

## License

MIT — see [LICENSE](LICENSE).
