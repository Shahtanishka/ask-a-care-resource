import csv
import json
from collections import defaultdict

from src.answering.answer import ACTIVE_MODEL, REFUSAL, answer_question, load_resources
from src.embeddings.retriever import PROJECT_ROOT

EVAL_FILE = PROJECT_ROOT / "data" / "evaluation" / "eval_questions.csv"
OUT_FILE = PROJECT_ROOT / "data" / "evaluation" / "answers.jsonl"


def source_of(chunk_id):
    return chunk_id.split("-")[0]


def load_eval():
    with open(EVAL_FILE, "r", encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def rate(count, total):
    return f"{count}/{total} = {count / total:.2f}" if total else "n/a"


def save(records):
    with open(OUT_FILE, "w", encoding="utf-8") as file:
        for r in records:
            file.write(json.dumps(r, ensure_ascii=False) + "\n")


def main():
    rows = load_eval()
    print(f"Model: {ACTIVE_MODEL} | {len(rows)} questions")

    resources = load_resources()
    records = []

    for i, row in enumerate(rows, start=1):
        answerable = row["answerable"].strip().lower() == "true"
        expected = {s for s in row["expected_source_ids"].split(";") if s}

        result = answer_question(row["question"], resources)
        retrieved_sources = {source_of(c) for c in result["retrieved_ids"]}
        cited_sources = {source_of(c) for c in result["cited_ids"]}

        record = {
            "id": row["id"],
            "model": ACTIVE_MODEL,
            "language": row["language"],
            "style": row.get("style", ""),
            "answerable": answerable,
            "question": row["question"],
            "answer": result["answer"],
            "error": result["error"],
            "refused_strict": result["refused"],
            "refused_lenient": REFUSAL.lower() in result["answer"].lower(),
            "citations_ok": result["citations_ok"],
            "cited_ids": result["cited_ids"],
            "retrieved_ids": result["retrieved_ids"],
            "retrieval_hit_at_5": bool(expected & retrieved_sources) if answerable else None,
            "cited_expected": bool(expected & cited_sources) if answerable else None,
            "total_seconds": result["total_seconds"],
        }
        records.append(record)
        save(records)  # save after every question so a crash doesn't lose the run
        print(f"[{i}/{len(rows)}] {row['id']} strict={record['refused_strict']} "
              f"lenient={record['refused_lenient']} cited_ok={record['citations_ok']} "
              f"{record['total_seconds']}s"
              + (f" ERROR: {record['error'][:80]}" if record["error"] else ""))

    ok = [r for r in records if not r["error"]]
    ans = [r for r in ok if r["answerable"]]
    unans = [r for r in ok if not r["answerable"]]
    answered = [r for r in ans if not r["refused_lenient"]]

    print(f"\nCOMPLETED: {len(ok)}/{len(rows)} questions | model: {ACTIVE_MODEL}")
    print("ERRORS (excluded from scores):", [r["id"] for r in records if r["error"]])

    print("\nREFUSAL ON UNANSWERABLE")
    print("strict (exact phrase only):  ", rate(sum(r["refused_strict"] for r in unans), len(unans)))
    print("lenient (phrase anywhere):   ", rate(sum(r["refused_lenient"] for r in unans), len(unans)))

    false_ref = [r for r in ans if r["refused_lenient"]]
    print("\nFALSE REFUSALS ON ANSWERABLE (lenient)")
    print("false refusals:              ", rate(len(false_ref), len(ans)))
    print("  of which retrieval missed top-5:",
          rate(sum(1 for r in false_ref if not r["retrieval_hit_at_5"]), len(false_ref)))
    print("  ids:", [r["id"] for r in false_ref])

    print("\nCITATIONS")
    print("valid (all answers):         ", rate(sum(r["citations_ok"] for r in ok), len(ok)))
    print("answered, cites expected src:", rate(sum(r["cited_expected"] for r in answered), len(answered)))
    print("invalid-citation ids:", [r["id"] for r in ok if not r["citations_ok"]])

    for label, key in (("LANGUAGE", "language"), ("STYLE", "style")):
        groups = defaultdict(list)
        for r in ans:
            if r[key]:
                groups[r[key]].append(r)
        if groups:
            print(f"\nBY {label} (false refusal rate on answerable)")
            for name, rs in groups.items():
                print(f"  {name}: {rate(sum(r['refused_lenient'] for r in rs), len(rs))}")

    times = sorted(r["total_seconds"] for r in ok)
    if times:
        print(f"\nLATENCY: median {times[len(times) // 2]}s, max {times[-1]}s")

    print("\nSaved:", OUT_FILE)


if __name__ == "__main__":
    main()