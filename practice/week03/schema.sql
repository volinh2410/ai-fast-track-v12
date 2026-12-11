-- Tuan 3: bang chunk + pgvector (384 chieu = MiniLM local)
CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS document_chunks (
    id              BIGSERIAL PRIMARY KEY,
    doc_id          TEXT NOT NULL,          -- vd REQ-01
    project_id      TEXT NOT NULL,          -- ALPHA | BETA | GAMMA (dung de loc quyen)
    category        TEXT,                   -- requirements / technical / pm
    title           TEXT,
    chunk_index     INT NOT NULL,           -- thu tu chunk trong 1 doc
    content         TEXT NOT NULL,          -- text chunk
    token_estimate  INT NOT NULL,
    char_start      INT NOT NULL,           -- vi tri nguon trong file goc
    char_end        INT NOT NULL,
    embedding       vector(384) NOT NULL,   -- vector nghia
    embedding_model TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (doc_id, chunk_index)
);

-- Loc theo project nhanh hon khi search
CREATE INDEX IF NOT EXISTS document_chunks_project_idx
    ON document_chunks (project_id);

-- Corpus chi 15 doc: quet cosine tuan tu la du.
-- Sau nay corpus lon: CREATE INDEX ... USING hnsw (embedding vector_cosine_ops);
