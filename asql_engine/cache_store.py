"""
ASQL Cache Store & Shell Downloader
Disk caching of research PDFs, hit tracking, and direct terminal shell downloads.
"""

import json
import logging
import os
import re
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

import httpx

try:
    from asql_engine.config import CACHE_DIR, DB_PATH, PORT_MAIN
except ImportError:
    from .config import CACHE_DIR, DB_PATH, PORT_MAIN

logger = logging.getLogger("asql.cache")


def get_cache_stats() -> Dict[str, Any]:
    conn = sqlite3.connect(str(DB_PATH))
    try:
        total = conn.execute("SELECT COUNT(*) FROM paper_cache").fetchone()[0]
        hits = conn.execute("SELECT SUM(hit_count) FROM paper_cache").fetchone()[0] or 0
        total_bytes = conn.execute("SELECT SUM(file_size_bytes) FROM paper_cache").fetchone()[0] or 0
        hit_ratio = round((hits / max(1, hits + total)) * 100.0, 1)

        disk_files = list(CACHE_DIR.glob("*.*"))
        disk_bytes = sum(f.stat().st_size for f in disk_files if f.is_file())

        return {
            "cached_papers_count": total,
            "total_hits": hits,
            "hit_ratio_pct": hit_ratio,
            "disk_size_mb": round((total_bytes or disk_bytes) / (1024.0 * 1024.0), 2),
            "storage_path": str(CACHE_DIR)
        }
    finally:
        conn.close()


def list_cached_papers(limit: int = 50) -> List[Dict[str, Any]]:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute("""
            SELECT paper_id, title, doi, arxiv_id, pdf_url, file_size_bytes, hit_count, created_at, last_accessed
            FROM paper_cache ORDER BY last_accessed DESC LIMIT ?
        """, (limit,)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


async def get_or_download_pdf(paper_id: str) -> Tuple[Optional[bytes], str, int]:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    paper = None
    try:
        cached = conn.execute("SELECT * FROM paper_cache WHERE paper_id = ?", (paper_id,)).fetchone()
        if cached and cached["disk_path"] and os.path.exists(cached["disk_path"]):
            conn.execute("UPDATE paper_cache SET hit_count = hit_count + 1, last_accessed = CURRENT_TIMESTAMP WHERE paper_id = ?", (paper_id,))
            conn.commit()
            with open(cached["disk_path"], "rb") as f:
                data = f.read()
            fname = re.sub(r"[^\w.-]", "_", cached["title"][:40]) + ".pdf"
            return data, fname, 200

        paper = conn.execute("SELECT * FROM papers WHERE paper_id = ?", (paper_id,)).fetchone()
    finally:
        conn.close()

    if not paper:
        return None, "not_found.pdf", 404

    pdf_url = paper["pdf_url"]
    arxiv_id = paper["arxiv_id"]
    doi = paper["doi"]

    if not pdf_url and arxiv_id:
        clean_arxiv = re.sub(r"v\d+$", "", arxiv_id.replace("arxiv:", ""))
        pdf_url = f"https://arxiv.org/pdf/{clean_arxiv}.pdf"
    elif not pdf_url and doi:
        pdf_url = f"https://doi.org/{doi}"

    if not pdf_url:
        summary = (
            f"Paper ID: {paper_id}\n"
            f"Title: {paper['title']}\n"
            f"Authors: {paper['authors']}\n"
            f"Venue: {paper['venue']} ({paper['year']})\n\n"
            f"Abstract:\n{paper['abstract']}\n"
        ).encode("utf-8")
        return summary, f"{paper_id}_summary.txt", 200

    try:
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
        async with httpx.AsyncClient(timeout=25.0, follow_redirects=True, headers=headers) as client:
            resp = await client.get(pdf_url)
            if resp.status_code == 200 and len(resp.content) > 500:
                data = resp.content
                clean_name = re.sub(r"[^\w.-]", "_", paper["title"][:40]) + ".pdf"
                local_path = CACHE_DIR / f"{paper_id}.pdf"
                with open(local_path, "wb") as f:
                    f.write(data)

                conn = sqlite3.connect(str(DB_PATH))
                try:
                    conn.execute("""
                        INSERT OR REPLACE INTO paper_cache 
                        (paper_id, title, doi, arxiv_id, pdf_url, file_size_bytes, disk_path, hit_count)
                        VALUES (?, ?, ?, ?, ?, ?, ?, 1)
                    """, (paper_id, paper["title"], doi, arxiv_id, pdf_url, len(data), str(local_path)))
                    conn.commit()
                finally:
                    conn.close()
                return data, clean_name, 200
    except Exception as e:
        logger.warning(f"Download PDF note for {paper_id}: {e}")

    summary = (
        f"Title: {paper['title']}\n"
        f"Authors: {paper['authors']}\n"
        f"Venue: {paper['venue']} ({paper['year']})\n"
        f"URL: {pdf_url or doi}\n\n"
        f"Abstract:\n{paper['abstract']}\n"
    ).encode("utf-8")
    return summary, f"{paper_id}_brief.txt", 200


def export_library(session_id: Optional[str] = None, format: str = "json") -> Tuple[str, str, str]:
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    try:
        where = "WHERE session_id = ?" if session_id else ""
        params = (session_id,) if session_id else ()
        rows = conn.execute(f"SELECT * FROM papers {where} ORDER BY year DESC", params).fetchall()
        papers = [dict(r) for r in rows]
    finally:
        conn.close()

    if format == "csv":
        import csv
        import io
        out = io.StringIO()
        if papers:
            writer = csv.DictWriter(out, fieldnames=["paper_id", "title", "authors", "year", "venue", "cluster_name", "doi", "arxiv_id", "pdf_url"])
            writer.writeheader()
            for p in papers:
                writer.writerow({k: p.get(k, "") for k in ["paper_id", "title", "authors", "year", "venue", "cluster_name", "doi", "arxiv_id", "pdf_url"]})
        return out.getvalue(), "papers_export.csv", "text/csv"

    elif format == "bibtex":
        entries = []
        for p in papers:
            auth_key = re.sub(r"[^\w]", "", (p["authors"].split(",")[0] if p.get("authors") else "Paper") + str(p.get("year", 2024)))
            entries.append(
                f"@article{{{auth_key},\n"
                f"  title = {{{p.get('title')}}},\n"
                f"  author = {{{p.get('authors')}}},\n"
                f"  year = {{{p.get('year')}}},\n"
                f"  journal = {{{p.get('venue')}}},\n"
                f"  url = {{{p.get('pdf_url') or ''}}}\n"
                f"}}\n"
            )
        return "\n".join(entries), "references.bib", "application/x-bibtex"

    else:
        return json.dumps(papers, indent=2), "papers_export.json", "application/json"


def get_shell_commands(paper_id: str, port: int = PORT_MAIN) -> Dict[str, str]:
    return {
        "curl_bash": f'curl -fsSL "http://127.0.0.1:{port}/api/cache/download?paper_id={paper_id}" -o "{paper_id}.pdf"',
        "powershell": f'Invoke-WebRequest -Uri "http://127.0.0.1:{port}/api/cache/download?paper_id={paper_id}" -OutFile "{paper_id}.pdf"',
        "wget": f'wget -O "{paper_id}.pdf" "http://127.0.0.1:{port}/api/cache/download?paper_id={paper_id}"'
    }
