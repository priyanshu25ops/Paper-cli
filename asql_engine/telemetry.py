"""
ASQL Telemetry & Observability Engine
Tracks API round-trips, latencies, prompt token consumption,
and Grafana time-series metrics with accurate timestamps.
"""

import datetime
import logging
import sqlite3
import time
from typing import Any, Dict, List, Optional

try:
    from asql_engine.config import DB_PATH
except ImportError:
    from .config import DB_PATH

logger = logging.getLogger("asql.telemetry")


def record_api_call(
    provider: str,
    endpoint: str,
    latency_ms: float,
    status_code: int = 200,
    payload_size_bytes: int = 0
) -> None:
    conn = sqlite3.connect(str(DB_PATH))
    try:
        conn.execute("""
            INSERT INTO api_audit_log (provider, endpoint, status_code, latency_ms, payload_size_bytes)
            VALUES (?, ?, ?, ?, ?)
        """, (provider, endpoint, status_code, round(latency_ms, 2), payload_size_bytes))
        conn.commit()
    except Exception as e:
        logger.warning(f"Telemetry API record note: {e}")
    finally:
        conn.close()


def record_prompt_execution(
    prompt_name: str,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    latency_ms: float,
    prompt_preview: str = "",
    response_preview: str = ""
) -> None:
    cost = ((prompt_tokens * 0.15) + (completion_tokens * 0.60)) / 1_000_000.0
    conn = sqlite3.connect(str(DB_PATH))
    try:
        conn.execute("""
            INSERT INTO prompt_audit_log 
            (prompt_name, model, prompt_tokens, completion_tokens, total_tokens, estimated_cost_usd, latency_ms, prompt_preview, response_preview)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            prompt_name,
            model,
            prompt_tokens,
            completion_tokens,
            prompt_tokens + completion_tokens,
            round(cost, 6),
            round(latency_ms, 2),
            prompt_preview[:250],
            response_preview[:250]
        ))
        conn.commit()
    except Exception as e:
        logger.warning(f"Telemetry prompt record note: {e}")
    finally:
        conn.close()


def get_telemetry_report() -> Dict[str, Any]:
    """Provides high-density metrics for the Grafana dashboard."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        total_api = conn.execute("SELECT COUNT(*) FROM api_audit_log").fetchone()[0]
        avg_lat = conn.execute("SELECT AVG(latency_ms) FROM api_audit_log").fetchone()[0] or 0.0

        p95_row = conn.execute("""
            SELECT latency_ms FROM api_audit_log ORDER BY latency_ms ASC 
            LIMIT 1 OFFSET CAST((SELECT COUNT(*) FROM api_audit_log) * 0.95 AS INTEGER)
        """).fetchone()
        p95_lat = p95_row[0] if p95_row else avg_lat

        errors = conn.execute("SELECT COUNT(*) FROM api_audit_log WHERE status_code >= 400").fetchone()[0]
        err_pct = round((errors / max(1, total_api)) * 100.0, 2)

        total_prompts = conn.execute("SELECT COUNT(*) FROM prompt_audit_log").fetchone()[0]
        total_tokens = conn.execute("SELECT SUM(total_tokens) FROM prompt_audit_log").fetchone()[0] or 0
        total_cost = conn.execute("SELECT SUM(estimated_cost_usd) FROM prompt_audit_log").fetchone()[0] or 0.0

        providers = conn.execute("""
            SELECT provider, COUNT(*) as calls, AVG(latency_ms) as avg_latency,
                   SUM(CASE WHEN status_code = 200 THEN 1 ELSE 0 END) as ok_calls,
                   SUM(CASE WHEN status_code >= 400 THEN 1 ELSE 0 END) as err_calls
            FROM api_audit_log
            GROUP BY provider
            ORDER BY calls DESC
        """).fetchall()

        recent_calls = conn.execute("""
            SELECT id, provider, endpoint, status_code, latency_ms, payload_size_bytes, created_at
            FROM api_audit_log ORDER BY id DESC LIMIT 20
        """).fetchall()

        recent_prompts = conn.execute("""
            SELECT id, prompt_name, model, total_tokens, estimated_cost_usd, latency_ms, prompt_preview, response_preview, created_at
            FROM prompt_audit_log ORDER BY id DESC LIMIT 15
        """).fetchall()

        return {
            "summary": {
                "total_api_calls": total_api,
                "avg_latency_ms": round(avg_lat, 1),
                "p95_latency_ms": round(p95_lat, 1),
                "error_rate_pct": err_pct,
                "total_prompts": total_prompts,
                "total_tokens": total_tokens,
                "total_cost_usd": round(total_cost, 4),
            },
            "providers": [dict(r) for r in providers],
            "recent_api_calls": [dict(r) for r in recent_calls],
            "recent_prompts": [dict(r) for r in recent_prompts]
        }
    finally:
        conn.close()
