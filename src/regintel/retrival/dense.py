from sqlalchemy import text


def dense_retrieval(query_embedding, top_k=5, db_engine=None):

    # Import the local database only when no engine is provided.
    if db_engine is None:
        from regintel.database.connection import engine
        db_engine = engine

    query = text("""
        SELECT
            chunk_id,
            document_id,
            circular_number,
            circular_date,
            issuer,
            subject,
            source_pages,
            chunk_text,
            embedding <=> CAST(:query_embedding AS vector)
                AS cosine_distance
        FROM regulatory_chunks
        WHERE embedding IS NOT NULL
        ORDER BY embedding <=> CAST(:query_embedding AS vector)
        LIMIT :top_k
    """)

    with db_engine.connect() as connection:
        results = connection.execute(
            query,
            {
                "query_embedding": query_embedding,
                "top_k": top_k
            }
        )

        retrieved_chunks = [
            dict(row) for row in results.mappings().all()
        ]

    return retrieved_chunks
