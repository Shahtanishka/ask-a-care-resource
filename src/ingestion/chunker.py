import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_FILE = PROJECT_ROOT / "data" / "processed" / "extracted.jsonl"
OUTPUT_FILE = PROJECT_ROOT / "data" / "processed" / "chunks.jsonl"

CHUNK_SIZE = 225
CHUNK_OVERLAP = 40

# Page furniture with no information. Exact matches only, so facts like phone numbers are never removed.
# Keep entries lowercase: is_boilerplate lowercases the chunk before comparing.
BOILERPLATE = {
    "skip to main content",
    "share on",
    "share on facebook share of x (formerly twitter) share on linkedin",
    "high contrast normal",
    "not pressed",
    "says",
    "all categories",
    "for all categories",
    "as mentioned above",
    "uidai.gov.in",
    "quick answers on eligibility, tax benefit, nomination, account transfer and access.",
    "investor charter website policies tenders careers holidays pension cyber spotlight",
    "राजभाषा vigilance posh she-box right to information help & accessibility web information manager",
    "faqs glossary forms feedback contact us survey",
}


def is_boilerplate(text):
    """True for known junk chunks (menu labels, button text, footers)."""
    t = text.strip().lower()
    return t in BOILERPLATE or t == "sun mon tue wed thu fri sat"


def split_into_chunks(text):
    """Split text into overlapping word-based chunks."""
    words = text.split()
    chunks = []

    step = CHUNK_SIZE - CHUNK_OVERLAP

    for start in range(0, len(words), step):
        chunk_words = words[start:start + CHUNK_SIZE]

        if not chunk_words:
            break

        chunks.append(" ".join(chunk_words))

        if start + CHUNK_SIZE >= len(words):
            break

    return chunks


def create_chunks():
    all_chunks = []
    per_source = {}  # chunks created so far for each source, used for chunk_id

    with open(INPUT_FILE, "r", encoding="utf-8") as file:
        for line in file:
            segment = json.loads(line)
            source_id = segment["source_id"]

            for text_chunk in split_into_chunks(segment["text"]):
                if is_boilerplate(text_chunk):
                    continue

                n = per_source.get(source_id, 0)
                per_source[source_id] = n + 1

                all_chunks.append({
                    "chunk_id": f"{source_id}-{n:03d}",
                    "source_id": source_id,
                    "title": segment["title"],
                    "url": segment["url"],
                    "section": segment["section"],
                    "page": segment["page"],
                    "n_words": len(text_chunk.split()),
                    "text": text_chunk
                })

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as file:
        for chunk in all_chunks:
            file.write(json.dumps(chunk, ensure_ascii=False) + "\n")

    print(f"Total chunks created: {len(all_chunks)}")
    print(f"Saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    create_chunks()