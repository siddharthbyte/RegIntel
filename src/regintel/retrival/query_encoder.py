from functools import lru_cache
from sentence_transformers import SentenceTransformer


MODEL_NAME = "BAAI/bge-base-en-v1.5"


@lru_cache(maxsize=1)
def load_embedding_model():

    model = SentenceTransformer(
        MODEL_NAME,
        device="cpu"
    )

    return model


def encode_query(query: str):

    model = load_embedding_model()

    # BGE retrieval instruction for queries
    instructed_query = (
        "Represent this sentence for searching relevant passages: "
        + query
    )

    query_embedding = model.encode(
        instructed_query,
        normalize_embeddings=True,
        convert_to_numpy=True,
        show_progress_bar=False
    )

    return query_embedding
