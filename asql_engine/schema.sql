-- ASQL Research Intelligence Engine — Core Relational Schema
-- Database: SQLite 3 with FTS5

-- 1. Research Sessions Table
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY,
    user_idea TEXT NOT NULL,
    chosen_domain TEXT,
    stage INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Domain Branches Table (Generated 5-6 Angles)
CREATE TABLE IF NOT EXISTS domain_branches (
    branch_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(session_id),
    title TEXT NOT NULL,
    description TEXT,
    rationale TEXT,
    search_queries TEXT, -- JSON array of generated sub-queries
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Papers Table (Cleaned & Canonical Metadata)
CREATE TABLE IF NOT EXISTS papers (
    paper_id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(session_id),
    title TEXT NOT NULL,
    authors TEXT,
    abstract TEXT,
    year INTEGER,
    doi TEXT,
    arxiv_id TEXT,
    pdf_url TEXT,
    source TEXT,
    venue TEXT,
    comment TEXT,
    cluster_id TEXT DEFAULT 'cluster-1',
    cluster_name TEXT DEFAULT 'General',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4. The 15 Academic Quality Metrics Table
CREATE TABLE IF NOT EXISTS paper_metrics (
    paper_id TEXT PRIMARY KEY REFERENCES papers(paper_id),
    session_id TEXT NOT NULL REFERENCES sessions(session_id),
    
    -- Category A: Authority & Validation
    peer_review_tier REAL DEFAULT 0.0,       -- 1.0 (Top tier: NeurIPS/ICLR/Nature), 0.6 (Regional), 0.2 (Preprint)
    citation_count INTEGER DEFAULT 0,        -- Raw citation count
    citation_velocity REAL DEFAULT 0.0,      -- Citations per year since publication
    author_authority REAL DEFAULT 0.0,       -- Institutional lab / author impact score
    
    -- Category B: Reproducibility & Practicality
    code_available INTEGER DEFAULT 0,        -- 1 if code repo found (GitHub/PWC), 0 otherwise
    dataset_available INTEGER DEFAULT 0,     -- 1 if dataset/benchmark artifacts linked
    version_maturity REAL DEFAULT 0.0,       -- 0.2 to 1.0 based on revision count (v1..v4+)
    open_access INTEGER DEFAULT 0,           -- 1 if verified direct open-access PDF
    
    -- Category C: Relevance & Specificity
    title_match REAL DEFAULT 0.0,            -- BM25/Lexical overlap with query in title
    semantic_similarity REAL DEFAULT 0.0,    -- Dense semantic cosine similarity
    category_fit REAL DEFAULT 0.0,           -- Direct alignment with core CS/AI primary categories
    domain_keyword_density REAL DEFAULT 0.0, -- Specific technical terminology density in abstract
    
    -- Category D: Novelty & Rigor
    empirical_rigor REAL DEFAULT 0.0,        -- Presence of ablation studies, error bars, baselines
    cross_domain_breadth INTEGER DEFAULT 1,  -- Number of cross-disciplinary archives
    recency_score REAL DEFAULT 0.0,          -- Exponential decay favoring recent breakthroughs
    
    -- Aggregate Pre-computed Quality Score
    composite_quality REAL DEFAULT 0.0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. Paper Rankings Table (RRF & Multi-Stage Cascade)
CREATE TABLE IF NOT EXISTS rankings (
    session_id TEXT NOT NULL,
    paper_id TEXT NOT NULL REFERENCES papers(paper_id),
    lexical_rank INTEGER DEFAULT 0,
    semantic_rank INTEGER DEFAULT 0,
    rrf_score REAL DEFAULT 0.0,
    final_score REAL DEFAULT 0.0,
    final_rank INTEGER DEFAULT 0,
    PRIMARY KEY (session_id, paper_id)
);

-- 6. AI Method & Research Gap Extractions Table
CREATE TABLE IF NOT EXISTS paper_analyses (
    paper_id TEXT PRIMARY KEY REFERENCES papers(paper_id),
    session_id TEXT NOT NULL,
    methods_used TEXT,       -- Core algorithms, architectures, loss functions
    datasets_used TEXT,      -- Benchmarks and datasets evaluated on
    key_findings TEXT,       -- Main empirical claims
    limitations TEXT,        -- Unresolved edge cases & bottlenecks
    what_to_do_next TEXT,    -- Concrete open research gap recommendation
    analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for lightning fast queries
CREATE INDEX IF NOT EXISTS idx_papers_session ON papers(session_id);
CREATE INDEX IF NOT EXISTS idx_metrics_session ON paper_metrics(session_id);
CREATE INDEX IF NOT EXISTS idx_rankings_session ON rankings(session_id, final_rank);
