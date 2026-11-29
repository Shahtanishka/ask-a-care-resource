
import json
from pathlib import Path

import faiss

from src.embeddings.embedder import (
    load_embedding_model
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

INDEX_FILE = PROJECT_ROOT / "data" / "vector_store" / "faiss.index"
METADATA_FILE = PROJECT_ROOT / "data" / "vector_store" / "metadata.jsonl"

TOP_K = 5


def load_metadata():
    """Load metadata corresponding to FAISS vector positions."""
    metadata = []

    with open(METADATA_FILE, "r", encoding="utf-8") as file:
        for line in file:
            metadata.append(json.loads(line))

    return metadata


def retrieve(question, model, index, metadata, top_k=TOP_K):
    """Retrieve the most relevant chunks for a question."""
    query = ["query: " + question]

    query_embedding = model.encode(
        query,
        normalize_embeddings=True
    )

    scores, indices = index.search(query_embedding, top_k)

    results = []

    for score, idx in zip(scores[0], indices[0]):
        if idx == -1:
            continue

        result = metadata[idx].copy()
        result["similarity_score"] = float(score)

        results.append(result)

    return results


def main():
    model = load_embedding_model()
    index = faiss.read_index(str(INDEX_FILE))
    metadata = load_metadata()

    question = input("\nAsk a question: ")

    results = retrieve(question, model, index, metadata)

    print("\nTop retrieved chunks:\n")

    for rank, result in enumerate(results, start=1):
        print(f"Rank: {rank}")
        print(f"Source: {result['title']}")
        print(f"Section: {result['section']}")
        print(f"Chunk ID: {result['chunk_id']}")
        print(f"Similarity: {result['similarity_score']:.4f}")
        print(f"Text: {result['text']}")
        print("-" * 70)


if __name__ == "__main__":
    main()
