from regintel.retrival.query_encoder import encode_query
from regintel.retrival.dense import dense_retrieval
from regintel.generation.llm import generate_answer

def format_context(retrieved_chunks: list[dict]) -> str:
    """
    Format retrieved regulatory chunks into context
    for the LLM.
    """

    context_parts = []

    for i, chunk in enumerate(retrieved_chunks, start=1):

        source = f"""
        Source {i}
        Circular Number: {chunk.get('circular_number')}
        Circular Date: {chunk.get('circular_date')}
        Issuer: {chunk.get('issuer')}
        Subject: {chunk.get('subject')}
        Pages: {chunk.get('source_pages')}

        Regulatory Text:
        {chunk.get('chunk_text')}
        """

        context_parts.append(source)

    return "\n\n".join(context_parts)




def run_rag_pipeline(question: str, top_k: int = 5) -> dict:
    """
    Execute the complete RAG pipeline:
    1. Encode the question
    2. Retrieve relevant regulatory chunks
    3. Format retrieved context
    4. Generate an answer using the LLM
    """

    # Step 1: Convert question into embedding
    query_embedding = encode_query(question)

    # Step 2: Retrieve relevant chunks
    retrieved_chunks = dense_retrieval(
        query_embedding=query_embedding,
        top_k=top_k
    )

    # Step 3: Format retrieved chunks
    context = format_context(retrieved_chunks)

    # Step 4: Generate answer
    answer = generate_answer(
        question=question,
        context=context
    )

    return {
        "question": question,
        "answer": answer,
        "sources": retrieved_chunks
    }

