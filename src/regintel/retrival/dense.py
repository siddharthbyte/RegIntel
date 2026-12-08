
from sqlalchemy import text
from regintel.database.connection import engine


def dense_retrieval(query_embedding, top_k=5):
    """
    Retrieve the most relevant regulatory chunks
    using cosine similarity.
    """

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

    with engine.connect() as connection:

        results = connection.execute(
            query,
            {
                "query_embedding": query_embedding,
                "top_k": top_k
            }
        )

        retrieved_chunks = [
            dict(row)
            for row in results.mappings().all()
        ]

    return retrieved_chunks
