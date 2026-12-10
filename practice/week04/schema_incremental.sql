-- Tuan 4: cot cho ingest incremental (khong sua file schema tuan 3).
-- chunk_id on dinh theo noi dung; content_hash / doc_hash de bo qua phan khong doi.

ALTER TABLE document_chunks
    ADD COLUMN IF NOT EXISTS chunk_id TEXT;

ALTER TABLE document_chunks
    ADD COLUMN IF NOT EXISTS content_hash TEXT;

ALTER TABLE document_chunks
    ADD COLUMN IF NOT EXISTS doc_hash TEXT;

-- chunk_id duy nhat khi da gan (hang cu co the NULL cho den lan ingest W4).
CREATE UNIQUE INDEX IF NOT EXISTS document_chunks_chunk_id_uidx
    ON document_chunks (chunk_id)
    WHERE chunk_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS document_chunks_doc_hash_idx
    ON document_chunks (doc_id, doc_hash);
