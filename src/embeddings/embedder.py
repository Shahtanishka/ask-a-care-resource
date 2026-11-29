
from sentence_transformers import SentenceTransformer


MODEL_NAME = "intfloat/multilingual-e5-small"


def load_embedding_model():
    """Load the multilingual E5 embedding model."""
    return SentenceTransformer(MODEL_NAME)


def generate_embeddings(chunks, model):
    """Convert document chunks into dense vector embeddings."""
    texts = [
        "passage: " + chunk["text"]
        for chunk in chunks
    ]

    embeddings = model.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=True
    )

    return embeddings
