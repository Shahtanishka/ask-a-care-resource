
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

# Sources kept in chunks.jsonl but not searchable.
# S029: pypdf mangled the legacy Marathi font.
EXCLUDED_SOURCES = {"S029"}

# S027-000 and S027-001 contain useful scheme information.
# S027-002 onward contains the large senior citizen home directory.
EXCLUDED_CHUNK_IDS = {
    f"S027-{i:03d}" for i in range(2, 148)
}


def load_chunks():
    """Load document chunks from the JSONL file."""
    chunks = []

    with open(CHUNKS_FILE, "r", encoding="utf-8") as file:
        for line in file:
            chunks.append(json.loads(line))

    return chunks


def build_index():
    """Generate embeddings and build a FAISS index."""
    all_chunks = load_chunks()

    chunks = [
        c for c in all_chunks
        if c["source_id"] not in EXCLUDED_SOURCES
        and c["chunk_id"] not in EXCLUDED_CHUNK_IDS
    ]

    print(f"Loaded {len(all_chunks)} chunks.")
    print(f"Excluded {len(all_chunks) - len(chunks)} chunks in total.")
    print(f"Excluded sources: {sorted(EXCLUDED_SOURCES)}")
    print("Excluded chunk IDs: S027-002 to S027-147")
    print(f"Indexing {len(chunks)} chunks.")

    model = load_embedding_model()
    embeddings = generate_embeddings(chunks, model)

    dimension = embeddings.shape[1]

    index = faiss.IndexFlatIP(dimension)
    index.add(embeddings)

    INDEX_DIR.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(INDEX_FILE))

    # Metadata row i must match FAISS vector row i.
    with open(METADATA_FILE, "w", encoding="utf-8") as file:
        for chunk in chunks:
            file.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    print(f"FAISS index saved: {INDEX_FILE}")
    print(f"Metadata saved: {METADATA_FILE}")
    print(f"Total vectors indexed: {index.ntotal}")


if __name__ == "__main__":
    build_index()
