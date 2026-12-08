CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS regulatory_chunks (
    chunk_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL,

    chunk_text TEXT NOT NULL,
    embedding VECTOR(768),

    circular_number TEXT,
    circular_date DATE,
    issuer TEXT,
    reference_number TEXT,
    publication_date DATE,
    department TEXT,
    subject TEXT,
    meant_for TEXT,

    pdf_url TEXT,
    source_pages INTEGER[],
    source_chunk_indices INTEGER[],

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

