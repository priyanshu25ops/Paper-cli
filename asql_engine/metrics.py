"""
Academic Literature Ranking & Quality Metrics Engine
Computes 15 mathematically grounded, defensible academic metrics for paper ranking.
"""

import math
import re
from datetime import datetime
from typing import Any, Dict, List, Optional

from . import vector_db

CURRENT_YEAR = 2026

# High-impact peer-reviewed venues
TOP_TIER_VENUES = {
    "neurips", "nips", "icml", "iclr", "cvpr", "iccv", "eccv", "acl", "emnlp", "naacl",
    "kdd", "aaai", "ijcai", "nature", "science", "ieee trans", "ieee tpami", "jmlr",
    "pnas", "acm", "siam"
}

SECONDARY_VENUES = {
    "workshop", "symposium", "springer", "elsevier", "wiley", "frontiers", "mdpi", "plos"
}

CORE_AI_CATEGORIES = {
    "cs.lg", "cs.ai", "cs.cl", "cs.cv", "cs.ir", "cs.ro", "cs.ne", "stat.ml"
}


def _tokenize(text: str) -> set[str]:
    return set(re.findall(r"\b[a-z]{3,}\b", text.lower()))


def compute_metrics(paper: Dict[str, Any], query_text: str) -> Dict[str, Any]:
    """
    Computes all 15 academic quality metrics for a paper given the query.
    Returns dictionary matching schema.sql paper_metrics columns.
    """
    title = (paper.get("title") or "").strip()
    abstract = (paper.get("abstract") or "").strip()
    comment = (paper.get("comment") or "").strip()
    venue = (paper.get("venue") or "").strip()
    source = (paper.get("source") or "").strip().lower()
    doi = (paper.get("doi") or "").strip()
    arxiv_id = (paper.get("arxiv_id") or "").strip()
    pdf_url = (paper.get("pdf_url") or "").strip()
    year = int(paper.get("year") or 2024)

    full_text = f"{title} {abstract} {comment} {venue}".lower()
    query_tokens = _tokenize(query_text)
    title_tokens = _tokenize(title)
    abstract_tokens = _tokenize(abstract)

    # 1. Peer-Review Tier (0.0 - 1.0)
    peer_review_tier = 0.2  # Base score for preprints
    venue_lower = venue.lower() + " " + comment.lower()
    if any(v in venue_lower for v in TOP_TIER_VENUES):
        peer_review_tier = 1.0
    elif any(v in venue_lower for v in SECONDARY_VENUES) or doi:
        peer_review_tier = 0.6

    # 2. Citation Count
    raw_citations = int(paper.get("citation_count") or 0)

    # 3. Citation Velocity (citations per year since release)
    years_active = max(1, CURRENT_YEAR - year)
    citation_velocity = round(raw_citations / float(years_active), 2)

    # 4. Author Authority Signal (based on team size & collaboration)
    authors_str = str(paper.get("authors") or "")
    author_list = [a.strip() for a in authors_str.split(",") if a.strip()]
    author_count = len(author_list)
    # Healthy research labs usually have 3-6 authors on core papers
    author_authority = round(min(1.0, 0.4 + (author_count * 0.1)), 2)

    # 5. Code Availability (1 or 0)
    has_code = 1 if ("github.com" in full_text or "code:" in full_text or "paperswithcode.com" in full_text or "gitlab.com" in full_text) else 0

    # 6. Dataset / Artifact Availability (1 or 0)
    has_dataset = 1 if ("huggingface.co" in full_text or "zenodo" in full_text or "kaggle.com" in full_text or "benchmark dataset" in full_text or "released dataset" in full_text) else 0

    # 7. Version Maturity (v1 = 0.25, v2 = 0.50, v3 = 0.75, v4+ = 1.0)
    version = 1
    m = re.search(r"v(\d+)", arxiv_id.lower())
    if m:
        version = int(m.group(1))
    elif "version" in comment.lower():
        vm = re.search(r"version\s*(\d+)", comment.lower())
        if vm:
            version = int(vm.group(1))
    version_maturity = round(min(1.0, version * 0.25), 2)

    # 8. Open Access Direct PDF Status (1 or 0)
    open_access = 1 if (pdf_url or arxiv_id or "open access" in full_text) else 0

    # 9. Title Lexical Match (Jaccard / Token Overlap)
    if query_tokens and title_tokens:
        overlap = len(query_tokens & title_tokens)
        title_match = round(min(1.0, overlap / float(len(query_tokens))), 3)
    else:
        title_match = 0.0

    # 10. Semantic Similarity (384-D Vector Cosine Similarity via Vector Database)
    try:
        query_vec = vector_db.generate_embedding(query_text)
        paper_text = f"{title} {abstract} {comment} {venue}"
        paper_vec = vector_db.generate_embedding(paper_text)
        cos_sim = vector_db.cosine_similarity(query_vec, paper_vec)
        semantic_similarity = round(float(cos_sim), 4)
    except Exception:
        if query_tokens and abstract_tokens:
            abs_overlap = len(query_tokens & abstract_tokens)
            semantic_similarity = round(min(1.0, (abs_overlap / float(len(query_tokens))) * 0.7 + title_match * 0.3), 3)
        else:
            semantic_similarity = title_match * 0.5

    # 11. Primary Category Fit
    category_fit = 0.5
    categories = paper.get("categories") or []
    if isinstance(categories, str):
        categories = [categories]
    cats_str = " ".join(categories).lower()
    if any(c in cats_str for c in CORE_AI_CATEGORIES) or source in ("arxiv", "pwc", "hf"):
        category_fit = 1.0
    elif "cs" in cats_str or "stat" in cats_str:
        category_fit = 0.75

    # 12. Domain Keyword Density
    tech_keywords = {"architecture", "ablation", "baseline", "benchmark", "loss", "convergence", "parameter", "state of the art", "sota", "transformer", "latency"}
    detected_tech = [k for k in tech_keywords if k in full_text]
    domain_keyword_density = round(min(1.0, len(detected_tech) / 6.0), 2)

    # 13. Empirical Rigor (Evidence of experiments, ablations, error bars)
    rigor_markers = {"ablation", "error bars", "confidence interval", "statistical significance", "p-value", "standard deviation", "baseline comparisons", "empirical evaluation"}
    detected_rigor = [r for r in rigor_markers if r in full_text]
    empirical_rigor = round(min(1.0, 0.3 + (len(detected_rigor) * 0.25)), 2)

    # 14. Cross-Domain Breadth (Number of cross-listed disciplines)
    cross_domain_breadth = max(1, min(5, len(categories) if categories else 1))

    # 15. Recency Score (Exponential decay: λ=0.15)
    delta_years = max(0, CURRENT_YEAR - year)
    recency_score = round(math.exp(-0.15 * delta_years), 3)

    return {
        "paper_id": paper.get("paper_id"),
        "peer_review_tier": peer_review_tier,
        "citation_count": raw_citations,
        "citation_velocity": citation_velocity,
        "author_authority": author_authority,
        "code_available": has_code,
        "dataset_available": has_dataset,
        "version_maturity": version_maturity,
        "open_access": open_access,
        "title_match": title_match,
        "semantic_similarity": semantic_similarity,
        "category_fit": category_fit,
        "domain_keyword_density": domain_keyword_density,
        "empirical_rigor": empirical_rigor,
        "cross_domain_breadth": cross_domain_breadth,
        "recency_score": recency_score,
        "composite_quality": 0.0  # Computed by SQLite ranking.sql
    }
