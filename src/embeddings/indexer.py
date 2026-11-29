
import json
from pathlib import Path

import faiss

from src.embeddings.embedder import (
    load_embedding_model,
    generate_embeddings
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

CHUNKS_FILE = PROJECT_ROOT / "data" / "processed" / "chunks.jsonl"
INDEX_DIR = PROJECT_ROOT / "data" / "vector_store"

INDEX_FILE = INDEX_DIR / "faiss.index"
METADATA_FILE = INDEX_DIR / "metadata.jsonl"


def load_chunks():
    """Load document chunks from the JSONL file."""
    chunks = []

    with open(CHUNKS_FILE, "r", encoding="utf-8") as file:
        for line in file:
            chunks.append(json.loads(line))

    return chunks


def build_index():
    """Generate embeddings and build a FAISS index."""
    chunks = load_chunks()

    print(f"Loaded {len(chunks)} chunks.")

    model = load_embedding_model()
    embeddings = generate_embeddings(chunks, model)

    dimension = embeddings.shape[1]

    index = faiss.IndexFlatIP(dimension)
    index.add(embeddings)

    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(INDEX_FILE))

    with open(METADATA_FILE, "w", encoding="utf-8") as file:
        for chunk in chunks:
            file.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    print(f"FAISS index saved: {INDEX_FILE}")
    print(f"Metadata saved: {METADATA_FILE}")
    print(f"Total vectors indexed: {index.ntotal}")


if __name__ == "__main__":
    build_index()
