"""
ASQL Vector Database Engine
Dense 384-dimensional vector embeddings, L2 normalization,
sub-millisecond cosine similarity scans, and JSON/CSV dataset export.
"""

import hashlib
import json
import logging
import math
import re
import sqlite3
import time
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

try:
    from asql_engine.config import DB_PATH, VECTOR_DIM
except ImportError:
    from .config import DB_PATH, VECTOR_DIM

logger = logging.getLogger("asql.vector_db")

_SEEDS = [17, 31, 67, 131, 257, 521]


def _tokenize(text: str) -> List[str]:
    words = re.findall(r"\b[a-z0-9_-]{2,}\b", text.lower())
    tokens = []
    for w in words:
        tokens.append(w)
        if len(w) > 4:
            for i in range(len(w) - 2):
                tokens.append(w[i:i+3])
    return tokens


def generate_embedding(text: str, dim: int = VECTOR_DIM) -> np.ndarray:
    """Deterministic dense 384-D vector with L2 unit normalization."""
    vec = np.zeros(dim, dtype=np.float32)
    tokens = _tokenize(text)
    if not tokens:
        return vec

    tf: Dict[str, float] = {}
    for t in tokens:
        tf[t] = tf.get(t, 0.0) + 1.0

    for token, count in tf.items():
        weight = 1.0 + math.log(count)
        token_bytes = token.encode("utf-8")
        h1 = int(hashlib.md5(token_bytes).hexdigest(), 16)
        h2 = int(hashlib.sha256(token_bytes).hexdigest(), 16)

        for seed_idx, seed in enumerate(_SEEDS):
            idx = (h1 + seed * h2 + seed_idx * 7919) % dim
            sign = 1.0 if ((h2 >> (seed_idx % 32)) & 1) == 0 else -1.0
            vec[idx] += sign * weight

    norm = np.linalg.norm(vec)
    if norm > 1e-12:
        vec = vec / norm
    return vec


def serialize_vector(vec: np.ndarray) -> bytes:
    return vec.astype(np.float32).tobytes()


def deserialize_vector(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)


def cosine_similarity(u: np.ndarray, v: np.ndarray) -> float:
    return max(0.0, min(1.0, float(np.dot(u, v))))


class VectorEngine:
    def __init__(self):
        self._cache: Dict[str, np.ndarray] = {}
        self._warmup()

    def _warmup(self) -> None:
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute("SELECT paper_id, embedding_blob FROM paper_embeddings").fetchall()
            for r in rows:
                self._cache[r["paper_id"]] = deserialize_vector(r["embedding_blob"])
            logger.info(f"Vector Engine loaded {len(self._cache)} vectors in memory.")
        except Exception as e:
            logger.warning(f"Vector warmup note: {e}")
        finally:
            conn.close()

    def index_papers_batch(self, papers: List[Dict[str, Any]], session_id: str) -> int:
        start_t = time.perf_counter()
        conn = sqlite3.connect(str(DB_PATH))
        count = 0
        try:
            for p in papers:
                pid = p["paper_id"]
                corpus = f"{p.get('title','')} {p.get('abstract','')} {p.get('venue','')} {p.get('authors','')}"
                vec = generate_embedding(corpus, dim=VECTOR_DIM)
                blob = serialize_vector(vec)
                preview = json.dumps([round(float(x), 4) for x in vec[:6]])
                conn.execute("""
                    INSERT OR REPLACE INTO paper_embeddings (paper_id, session_id, dim, embedding_blob, vector_preview)
                    VALUES (?, ?, ?, ?, ?)
                """, (pid, session_id, VECTOR_DIM, blob, preview))
                self._cache[pid] = vec
                count += 1
            conn.commit()
        finally:
            conn.close()
        elapsed = (time.perf_counter() - start_t) * 1000.0
        logger.info(f"Indexed {count} papers into Vector Database in {elapsed:.1f}ms.")
        return count

    def search(self, query: str, session_id: Optional[str] = None, top_k: int = 20, threshold: float = 0.0) -> List[Dict[str, Any]]:
        start_t = time.perf_counter()
        query_vec = generate_embedding(query, dim=VECTOR_DIM)

        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row
        try:
            where_sql = "WHERE e.session_id = ?" if session_id else ""
            params = (session_id,) if session_id else ()
            sql = f"""
                SELECT e.paper_id, e.session_id, e.embedding_blob,
                       p.title, p.authors, p.year, p.venue, p.source, p.cluster_name, p.pdf_url,
                       m.citation_count
                FROM paper_embeddings e
                JOIN papers p ON e.paper_id = p.paper_id
                LEFT JOIN paper_metrics m ON e.paper_id = m.paper_id
                {where_sql}
            """
            rows = conn.execute(sql, params).fetchall()
        finally:
            conn.close()

        if not rows:
            return []

        results = []
        for r in rows:
            pid = r["paper_id"]
            doc_vec = self._cache.get(pid)
            if doc_vec is None:
                doc_vec = deserialize_vector(r["embedding_blob"])
                self._cache[pid] = doc_vec

            sim = float(np.dot(query_vec, doc_vec))
            sim_score = max(0.0, min(1.0, sim))

            if sim_score >= threshold:
                results.append({
                    "paper_id": pid,
                    "session_id": r["session_id"],
                    "title": r["title"],
                    "authors": r["authors"],
                    "year": r["year"],
                    "venue": r["venue"],
                    "source": r["source"],
                    "cluster_name": r["cluster_name"],
                    "pdf_url": r["pdf_url"],
                    "citation_count": r["citation_count"] or 0,
                    "cosine_similarity": round(sim_score, 4),
                    "vector_distance": round(1.0 - sim_score, 4)
                })

        results.sort(key=lambda x: x["cosine_similarity"], reverse=True)
        top_results = results[:top_k]
        elapsed = (time.perf_counter() - start_t) * 1000.0
        return top_results

    def get_stats(self) -> Dict[str, Any]:
        conn = sqlite3.connect(str(DB_PATH))
        try:
            total_vecs = conn.execute("SELECT COUNT(*) FROM paper_embeddings").fetchone()[0]
            sessions = conn.execute("SELECT COUNT(DISTINCT session_id) FROM paper_embeddings").fetchone()[0]
        except Exception:
            total_vecs = len(self._cache)
            sessions = 1
        finally:
            conn.close()

        mem_bytes = len(self._cache) * VECTOR_DIM * 4
        return {
            "dimension": VECTOR_DIM,
            "metric": "cosine_similarity",
            "total_vectors": total_vecs,
            "cached_in_memory": len(self._cache),
            "sessions_indexed": sessions,
            "memory_usage_kb": round(mem_bytes / 1024.0, 2)
        }

    def export_embeddings(self, format: str = "json") -> Tuple[str, str, str]:
        """Exports vector embeddings with paper metadata."""
        conn = sqlite3.connect(str(DB_PATH))
        conn.row_factory = sqlite3.Row
        try:
            rows = conn.execute("""
                SELECT e.paper_id, e.session_id, e.dim, e.vector_preview,
                       p.title, p.authors, p.year, p.venue, p.cluster_name,
                       m.citation_count, r.final_score
                FROM paper_embeddings e
                JOIN papers p ON e.paper_id = p.paper_id
                LEFT JOIN paper_metrics m ON e.paper_id = m.paper_id
                LEFT JOIN rankings r ON e.paper_id = r.paper_id
                ORDER BY e.created_at DESC
            """).fetchall()
            items = [dict(r) for r in rows]
        finally:
            conn.close()

        if format == "csv":
            import csv
            import io
            out = io.StringIO()
            if items:
                writer = csv.DictWriter(out, fieldnames=["paper_id", "session_id", "title", "authors", "year", "venue", "cluster_name", "citation_count", "final_score", "vector_preview"])
                writer.writeheader()
                for it in items:
                    writer.writerow(it)
            return out.getvalue(), "asql_vectors_export.csv", "text/csv"
        else:
            return json.dumps(items, indent=2), "asql_vectors_export.json", "application/json"


_engine = VectorEngine()


def get_stats() -> Dict[str, Any]:
    return _engine.get_stats()


def search(query: str, session_id: Optional[str] = None, top_k: int = 20, threshold: float = 0.0) -> List[Dict[str, Any]]:
    return _engine.search(query, session_id=session_id, top_k=top_k, threshold=threshold)


def index_papers_batch(papers: List[Dict[str, Any]], session_id: str) -> int:
    return _engine.index_papers_batch(papers, session_id)


def export_embeddings(format: str = "json") -> Tuple[str, str, str]:
    return _engine.export_embeddings(format)
