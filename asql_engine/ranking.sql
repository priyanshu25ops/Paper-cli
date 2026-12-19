-- ASQL Research Intelligence Engine — Multi-Stage Ranking & Analytics Queries
-- Designed to be inspected and executed live in front of reviewers/professors.

-- 1. Composite Quality Score Calculation from 15 Metrics
-- Weighted linear combination across the 4 pillars: Authority, Reproducibility, Relevance, Rigor
UPDATE paper_metrics
SET composite_quality = (
    -- Authority (30%)
    (peer_review_tier * 0.15) +
    (MIN(citation_count / 100.0, 1.0) * 0.08) +
    (MIN(citation_velocity / 20.0, 1.0) * 0.04) +
    (author_authority * 0.03) +
    
    -- Reproducibility (25%)
    (code_available * 0.12) +
    (dataset_available * 0.05) +
    (version_maturity * 0.05) +
    (open_access * 0.03) +
    
    -- Relevance (30%)
    (title_match * 0.12) +
    (semantic_similarity * 0.12) +
    (category_fit * 0.04) +
    (domain_keyword_density * 0.02) +
    
    -- Novelty & Rigor (15%)
    (empirical_rigor * 0.06) +
    (MIN(cross_domain_breadth / 4.0, 1.0) * 0.04) +
    (recency_score * 0.05)
)
WHERE session_id = :session_id;

-- 2. Multi-Stage Hybrid Ranking Query
-- Combines RRF (Reciprocal Rank Fusion) with the 15-Metric Composite Quality
INSERT OR REPLACE INTO rankings (session_id, paper_id, lexical_rank, semantic_rank, rrf_score, final_score, final_rank)
WITH ranked_pool AS (
    SELECT 
        m.session_id,
        m.paper_id,
        ROW_NUMBER() OVER (PARTITION BY m.session_id ORDER BY m.title_match DESC) as lex_rank,
        ROW_NUMBER() OVER (PARTITION BY m.session_id ORDER BY m.semantic_similarity DESC) as sem_rank,
        m.composite_quality
    FROM paper_metrics m
    WHERE m.session_id = :session_id
),
scored_pool AS (
    SELECT 
        session_id,
        paper_id,
        lex_rank,
        sem_rank,
        -- RRF Formula with standard k=60
        (1.0 / (60.0 + lex_rank) + 1.0 / (60.0 + sem_rank)) as rrf,
        ((1.0 / (60.0 + lex_rank) + 1.0 / (60.0 + sem_rank)) * 50.0 + composite_quality * 50.0) as blended_score
    FROM ranked_pool
)
SELECT 
    session_id,
    paper_id,
    lex_rank,
    sem_rank,
    ROUND(rrf, 4),
    ROUND(blended_score, 2),
    ROW_NUMBER() OVER (PARTITION BY session_id ORDER BY blended_score DESC) as final_rank
FROM scored_pool;

-- 3. Verification Query for "Show Sir"
-- Returns top 15 papers joined with metrics and AI extracted methods
SELECT 
    r.final_rank,
    p.title,
    p.year,
    p.venue,
    p.source,
    m.code_available,
    m.peer_review_tier,
    m.citation_count,
    m.composite_quality,
    r.final_score,
    a.methods_used,
    a.what_to_do_next
FROM rankings r
JOIN papers p ON r.paper_id = p.paper_id
JOIN paper_metrics m ON r.paper_id = m.paper_id
LEFT JOIN paper_analyses a ON r.paper_id = a.paper_id
WHERE r.session_id = :session_id
ORDER BY r.final_rank ASC
LIMIT 15;
