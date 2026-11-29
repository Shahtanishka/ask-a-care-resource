
import json
import faiss
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))


from src.embeddings.embedder import (
    load_embedding_model,
    generate_embeddings
)

from src.embeddings.retriever import (
    INDEX_FILE,
    load_metadata,
    retrieve
)

from src.evaluation.evaluate import (
    load_eval,
    first_relevant_rank,
    summarise,
    KS,
    MAX_K
)


PROJECT_ROOT = INDEX_FILE.parents[2]
EXPERIMENT_CHUNKS_FILE = PROJECT_ROOT / "experiments" / "experiment_chunks.jsonl"
RESULTS_FILE = PROJECT_ROOT / "experiments" / "results.json"


def load_experiment_chunks():
    """Load experiment chunks using the same exclusions as the baseline."""
    chunks = []

    with open(EXPERIMENT_CHUNKS_FILE, "r", encoding="utf-8") as file:
        for line in file:
            chunk = json.loads(line)

            # Exclude the S027 senior citizen home directory.
            if chunk["source_id"] == "S027":
                number = int(chunk["chunk_id"].split("-EXP-")[1])
                if number >= 2:
                    continue

            chunks.append(chunk)

    return chunks


def evaluate_configuration(name, model, index, metadata, questions):
    """Evaluate one index using the existing evaluation metrics."""
    answerable = []
    unanswerable = []

    for row in questions:
        results = retrieve(
            row["question"],
            model,
            index,
            metadata,
            top_k=MAX_K,
            expand=False
        )

        is_answerable = row["answerable"].strip().lower() == "true"
        expected = {
            source for source in row["expected_source_ids"].split(";")
            if source
        }

        record = {
            "id": row["id"],
            "language": row["language"],
            "rank": (
                first_relevant_rank(results, expected)
                if is_answerable else None
            )
        }

        (answerable if is_answerable else unanswerable).append(record)

    language_results = {}

    languages = sorted({row["language"] for row in answerable})

    for language in languages:
        language_rows = [
            row for row in answerable
            if row["language"] == language
        ]
        language_results[language] = summarise(language_rows)

    return {
        "answerable_metrics": summarise(answerable),
        "language_metrics": language_results,
        "misses_at_10": [
            row["id"] for row in answerable
            if row["rank"] is None
        ],
        "answerable_questions": len(answerable),
        "unanswerable_questions": len(unanswerable)
    }


def main():
    print("Loading evaluation questions...")
    questions = load_eval()

    print("Loading embedding model...")
    model = load_embedding_model()

    # Baseline: existing 225/40 production index.
    print("\nEvaluating baseline (225/40)...")
    baseline_index = faiss.read_index(str(INDEX_FILE))
    baseline_metadata = load_metadata()

    baseline = evaluate_configuration(
        "baseline_225_40",
        model,
        baseline_index,
        baseline_metadata,
        questions
    )

    # Experiment: temporary 150/30 index.
    print("\nLoading experiment chunks...")
    experiment_chunks = load_experiment_chunks()

    print(f"Experiment chunks indexed: {len(experiment_chunks)}")

    print("\nGenerating experiment embeddings...")
    embeddings = generate_embeddings(experiment_chunks, model)

    experiment_index = faiss.IndexFlatIP(embeddings.shape[1])
    experiment_index.add(embeddings)

    experiment = evaluate_configuration(
        "experiment_150_30",
        model,
        experiment_index,
        experiment_chunks,
        questions
    )

    results = {
        "baseline_225_40": {
            "vectors": baseline_index.ntotal,
            **baseline
        },
        "experiment_150_30": {
            "vectors": experiment_index.ntotal,
            **experiment
        }
    }

    with open(RESULTS_FILE, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=4, ensure_ascii=False)

    print("\nBASELINE (225/40)")
    print(baseline["answerable_metrics"])
    print("Misses:", baseline["misses_at_10"])

    print("\nEXPERIMENT (150/30)")
    print(experiment["answerable_metrics"])
    print("Misses:", experiment["misses_at_10"])

    print("\nResults saved:", RESULTS_FILE)


if __name__ == "__main__":
    main()
