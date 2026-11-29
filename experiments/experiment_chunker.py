
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

INPUT_FILE = PROJECT_ROOT / "data" / "processed" / "extracted.jsonl"

CHUNK_SIZE = 150
CHUNK_OVERLAP = 30


def chunk_text(text):
    """Split text into word-based chunks with overlap."""
    words = text.split()
    chunks = []

    start = 0

    while start < len(words):
        end = start + CHUNK_SIZE
        chunks.append(" ".join(words[start:end]))

        if end >= len(words):
            break

        start = end - CHUNK_OVERLAP

    return chunks


def build_experiment_chunks():
    """Create 150/30 chunks while preserving source metadata."""
    output_file = PROJECT_ROOT / "experiments" / "experiment_chunks.jsonl"

    total_chunks = 0
    source_counters = {}

    with open(INPUT_FILE, "r", encoding="utf-8") as source_file, \
         open(output_file, "w", encoding="utf-8") as output_file_handle:

        for line in source_file:
            record = json.loads(line)
            text = record.get("text", "").strip()

            if not text:
                continue

          

            source_id = record["source_id"]

            if source_id == "S029":
                continue

            for chunk in chunk_text(text):
                chunk_number = source_counters.get(source_id, 0)

                result = {
                    "chunk_id": f"{source_id}-EXP-{chunk_number:03d}",
                    "source_id": source_id,
                    "title": record.get("title"),
                    "url": record.get("url"),
                    "section": record.get("section"),
                    "page": record.get("page"),
                    "n_words": len(chunk.split()),
                    "text": chunk
                }

                output_file_handle.write(
                    json.dumps(result, ensure_ascii=False) + "\n"
                )

                source_counters[source_id] = chunk_number + 1
                total_chunks += 1

    print(f"Experiment chunks created: {total_chunks}")
    print(f"Chunk size: {CHUNK_SIZE}")
    print(f"Overlap: {CHUNK_OVERLAP}")
    print(f"Output: {output_file}")


if __name__ == "__main__":
    build_experiment_chunks()
