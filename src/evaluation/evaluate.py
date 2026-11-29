import csv
import json
import sys
from collections import defaultdict

import faiss

from src.embeddings.embedder import load_embedding_model
from src.embeddings.retriever import INDEX_FILE, PROJECT_ROOT, load_metadata, retrieve

# Run with:  python -m src.evaluation.evaluate            (headers only)
#            python -m src.evaluation.evaluate --expand   (headers + query expansion)
EXPAND = "--expand" in sys.argv

EVAL_FILE = PROJECT_ROOT / "data" / "evaluation" / "eval_questions.csv"
RESULTS_FILE = PROJECT_ROOT / "data" / "evaluation" / (
    "retrieval_results_expanded.jsonl" if EXPAND else "retrieval_results_headers_only.jsonl"
)

KS = [1, 3, 5, 10]
MAX_K = max(KS)


def load_eval():
    with open(EVAL_FILE, "r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def first_relevant_rank(results, expected):
    """1-based rank of the first chunk from an expected source, or None."""
    for rank, result in enumerate(results, start=1):
        if result["source_id"] in expected:
            return rank
    return None


def summarise(rows):
    n = len(rows)
    summary = {f"recall@{k}": sum(1 for r in rows if r["rank"] and r["rank"] <= k) / n for k in KS}
    summary["mrr"] = sum(1 / r["rank"] for r in rows if r["rank"]) / n
    summary["n"] = n
    return summary


def main():
    print("Query expansion:", "ON" if EXPAND else "OFF")

    model = load_embedding_model()
    index = faiss.read_index(str(INDEX_FILE))
    metadata = load_metadata()

    answerable, unanswerable, details = [], [], []

    for row in load_eval():
        results = retrieve(row["question"], model, index, metadata, top_k=MAX_K, expand=EXPAND)
        is_answerable = row["answerable"].strip().lower() == "true"
        expected = {s for s in row["expected_source_ids"].split(";") if s}
        top_score = results[0]["similarity_score"] if results else 0.0

        record = {
            "id": row["id"],
            "language": row["language"],
            "answerable": is_answerable,
            "rank": first_relevant_rank(results, expected) if is_answerable else None,
            "top1_score": top_score,
            "retrieved": [r["chunk_id"] for r in results],
        }
        details.append(record)
        (answerable if is_answerable else unanswerable).append(record)

    print("\nRETRIEVAL (answerable questions)")
    print("overall:", {k: round(v, 3) for k, v in summarise(answerable).items()})

    by_language = defaultdict(list)
    for r in answerable:
        by_language[r["language"]].append(r)
    for language, rows in by_language.items():
        print(language, {k: round(v, 3) for k, v in summarise(rows).items()})

    print("\nTOP-1 SCORE (for refusal threshold calibration)")
    if answerable:
        print("answerable   min/mean:", round(min(r["top1_score"] for r in answerable), 4),
              round(sum(r["top1_score"] for r in answerable) / len(answerable), 4))
    if unanswerable:
        print("unanswerable max/mean:", round(max(r["top1_score"] for r in unanswerable), 4),
              round(sum(r["top1_score"] for r in unanswerable) / len(unanswerable), 4))

    print("\nMISSES (no expected source in top", MAX_K, "):",
          [r["id"] for r in answerable if r["rank"] is None])

    with open(RESULTS_FILE, "w", encoding="utf-8") as file:
        for r in details:
            file.write(json.dumps(r, ensure_ascii=False) + "\n")

    print("\nSaved:", RESULTS_FILE)


if __name__ == "__main__":
    main()