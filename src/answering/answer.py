import os
import re
import time

import faiss
from dotenv import load_dotenv
from google import genai
from google.genai import types

from src.embeddings.embedder import load_embedding_model
from src.embeddings.retriever import INDEX_FILE, TOP_K, load_metadata, retrieve

load_dotenv(override=True)

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash")
MAX_OUTPUT_TOKENS = 2000
REFUSAL = "I don't know from these sources"
CHUNK_ID_PATTERN = re.compile(r"S\d{3}-\d{3}")  # matches [S011-000] and [S011-000, S011-002]

SYSTEM_PROMPT = f"""You are a helpful assistant answering questions about senior citizen schemes and services in India.

Answer using ONLY the source passages provided.

Rules:
1. Do not use outside knowledge or make up facts.
2. If the passages do not contain enough information to answer the question, reply with exactly: "{REFUSAL}." Do not add explanations, alternative information, suggestions, or citations after the refusal.
3. Cite every factual claim with the exact source ID in square brackets, like [S011-000]. Cite only IDs that appear in the passages.
4. Never invent phone numbers, eligibility conditions, amounts, dates, application status or guarantees. Copy numbers exactly as written.
5. If the sources give only partial information (for example a different age group or state), say what they establish and what they do not.
6. Reply in the language and style of the question (English, Hinglish or Marathi). Keep it short and clear.
7. Distinguish between schemes that give direct benefits to individuals and schemes that give grants or assistance to implementing agencies. Never imply that an individual is automatically eligible for a scheme just because they belong to its target group."""


def load_resources():
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("GEMINI_API_KEY not found. Check your project-root .env file.")

    return {
        "model": load_embedding_model(),
        "index": faiss.read_index(str(INDEX_FILE)),
        "metadata": load_metadata(),
        "client": genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=60000)),
    }


def build_context(chunks):
    """Label each chunk with its ID. URLs stay in metadata, not in the prompt."""
    blocks = []
    for chunk in chunks:
        header = f"[{chunk['chunk_id']}] {chunk.get('title') or 'Unknown'}"
        if chunk.get("section"):
            header += f" | {chunk['section']}"
        blocks.append(f"{header}\n{chunk['text']}")
    return "\n\n".join(blocks)


def call_llm(client, question, context, retries=2):
    prompt = f"Sources:\n\n{context}\n\nQuestion: {question}\n\nAnswer:"
    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        temperature=0.0,
        max_output_tokens=MAX_OUTPUT_TOKENS,
        thinking_config=types.ThinkingConfig(thinking_budget=0),
    )

    for attempt in range(retries + 1):
        try:
            response = client.models.generate_content(
                model=GEMINI_MODEL, contents=prompt, config=config
            )
            return (response.text or "").strip()
        except Exception as error:
            transient = any(code in str(error) for code in ("429", "500", "503"))
            if transient and attempt < retries:
                time.sleep(5 * (attempt + 1))
                continue
            raise


def is_refusal(answer):
    """True if the answer is just the refusal phrase, with or without a final period."""
    return answer.strip().rstrip(".").strip().lower() == REFUSAL.lower()


def answer_question(question, resources, top_k=TOP_K, expand=False):
    """Return a structured result so the evaluation can score it."""
    start = time.perf_counter()

    chunks = retrieve(question, resources["model"], resources["index"],
                      resources["metadata"], top_k=top_k, expand=expand)
    retrieval_seconds = time.perf_counter() - start
    retrieved_ids = [c["chunk_id"] for c in chunks]

    answer, error = "", None
    llm_start = time.perf_counter()
    if not chunks:
        answer = REFUSAL + "."
    else:
        try:
            answer = call_llm(resources["client"], question, build_context(chunks))
        except Exception as exc:
            error = str(exc)
    llm_seconds = time.perf_counter() - llm_start

    cited_ids = list(dict.fromkeys(CHUNK_ID_PATTERN.findall(answer)))
    invalid_ids = [c for c in cited_ids if c not in retrieved_ids]
    refused = is_refusal(answer)

    return {
        "question": question,
        "answer": answer,
        "error": error,
        "refused": refused,
        "cited_ids": cited_ids,
        "invalid_cited_ids": invalid_ids,
        # A non-refusal must cite something, and only chunks that were retrieved.
        "citations_ok": not invalid_ids and (refused or bool(cited_ids)),
        "retrieved_ids": retrieved_ids,
        "retrieval_seconds": round(retrieval_seconds, 3),
        "llm_seconds": round(llm_seconds, 3),
        "total_seconds": round(time.perf_counter() - start, 3),
    }


def main():
    print("Loading embedding model and vector index...")
    resources = load_resources()
    print(f"\nAsk-a-Care-Resource is ready (model: {GEMINI_MODEL}). Type 'exit' to quit.")

    while True:
        question = input("\nYou: ").strip()
        if question.lower() in {"exit", "quit"}:
            break
        if not question:
            continue

        result = answer_question(question, resources)

        if result["error"]:
            print("\nError while generating the answer:", result["error"])
            continue

        print("\nAssistant:", result["answer"])
        print("Cited:", result["cited_ids"] or "none")
        if not result["citations_ok"]:
            print("WARNING: missing or invalid citations. Invalid IDs:", result["invalid_cited_ids"])
        print(f"Latency: {result['total_seconds']}s "
              f"(retrieval {result['retrieval_seconds']}s, LLM {result['llm_seconds']}s)")


if __name__ == "__main__":
    main()