
import json
import os
import re
import time

import faiss
import requests
from dotenv import load_dotenv

from src.embeddings.embedder import load_embedding_model
from src.embeddings.retriever import INDEX_FILE, TOP_K, load_metadata, retrieve

load_dotenv(override=True)

LLM_PROVIDER = "Ollama (Local)"
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma3:4b")
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/generate")
ACTIVE_MODEL = f"{LLM_PROVIDER} - {OLLAMA_MODEL}"

MAX_OUTPUT_TOKENS = 800
CONTEXT_WINDOW = 4096
KEEP_ALIVE = "30m"
REFUSAL = "I don't know from these sources"
CHUNK_ID_PATTERN = re.compile(r"S\d{3}-\d{3}")

SYSTEM_PROMPT = f"""You answer questions about senior citizen schemes and services in India.
Use ONLY the source passages provided. Each passage starts with an ID like [S011-000].

Rules:
1. Use only facts written in the passages. No outside knowledge or assumptions.
2. If the passages do not answer the question, reply with exactly: "{REFUSAL}." and nothing else.
3. Format: for an ordinary question, answer in 1 to 4 short sentences. For questions about rules, conditions, eligibility or an overview, use bullet points, one fact per bullet, most important first, up to 8 bullets. Use plain language instead of copying legal wording. Do not add background, definitions or other schemes unless asked.
4. Every answer must identify the scheme or service by its full name before giving its details. Put the citation at the end of each factual sentence or bullet. Use only IDs from the Allowed citation IDs list. Never invent or guess a citation ID.5. One sentence or bullet uses one passage. Do not join facts from different passages.
6. Ignore passages about a different scheme, state or age group than the question.
7. Copy numbers, ages, amounts and phone numbers exactly. If a rate or date comes from a rule document, say it is as stated in that document and may be out of date.
8. If the sources give only part of the answer, say what they establish and what they do not.
9. Some schemes pay individuals and some only fund organisations. Do not say a person is eligible just because they belong to the target group.
10. Reply in the language of the question (English, Hinglish or Marathi).
11. Avoid repeating the same fact in different sentences. Give each fact only once, using the clearest wording.
12. Do not begin answers with a citation. Explain which scheme, programme or service the fact refers to before giving the information."""


def load_resources():
    """Load the embedding model, FAISS index and metadata."""
    return {
        "model": load_embedding_model(),
        "index": faiss.read_index(str(INDEX_FILE)),
        "metadata": load_metadata(),
        "client": None,
    }


def build_context(chunks):
    """Label each retrieved chunk with its ID."""
    blocks = []

    for chunk in chunks:
        header = f"[{chunk['chunk_id']}] {chunk.get('title') or 'Unknown'}"

        if chunk.get("section"):
            header += f" | {chunk['section']}"

        blocks.append(f"{header}\n{chunk['text']}")

    return "\n\n".join(blocks)


def build_payload(question, context, stream):
    """Build the Ollama request with the retrieved citation IDs."""
    allowed = ", ".join(
        f"[{chunk_id}]"
        for chunk_id in dict.fromkeys(CHUNK_ID_PATTERN.findall(context))
    )

    prompt = (
        f"Sources:\n\n{context}\n\n"
        f"Allowed citation IDs: {allowed}\n\n"
        f"Question: {question}\n\n"
        "Answer:"
    )

    return {
        "model": OLLAMA_MODEL,
        "system": SYSTEM_PROMPT,
        "prompt": prompt,
        "stream": stream,
        "keep_alive": KEEP_ALIVE,
        "options": {
            "temperature": 0,
            "num_predict": MAX_OUTPUT_TOKENS,
            "num_ctx": CONTEXT_WINDOW,
        },
    }


def call_llm(client, question, context, retries=1):
    """Generate a full answer with the local model."""
    for attempt in range(retries + 1):
        try:
            response = requests.post(
                OLLAMA_URL,
                json=build_payload(question, context, stream=False),
                timeout=(10, 300),
            )

            response.raise_for_status()
            return response.json()["response"].strip()

        except requests.ConnectionError:
            raise RuntimeError(
                "Cannot reach Ollama. Start it and check that "
                f"'ollama pull {OLLAMA_MODEL}' has been run."
            )

        except requests.RequestException:
            if attempt < retries:
                time.sleep(3)
                continue

            raise


def normalise_refusal(answer):
    """
    If the model includes the refusal phrase anywhere,
    replace the entire response with the exact refusal.
    """
    if REFUSAL.lower() in answer.lower():
        return REFUSAL + "."

    return answer.strip()


def stream_llm(client, question, context):
    """
    Generate the response using Ollama.
    Buffer the output so refusal normalisation happens
    before the answer is displayed.
    """
    response_parts = []

    try:
        with requests.post(
            OLLAMA_URL,
            json=build_payload(question, context, stream=True),
            stream=True,
            timeout=(10, 300),
        ) as response:

            response.raise_for_status()

            for line in response.iter_lines():
                if not line:
                    continue

                part = json.loads(line)

                if part.get("response"):
                    response_parts.append(part["response"])

                if part.get("done"):
                    break

        answer = "".join(response_parts).strip()
        answer = normalise_refusal(answer)

        retrieved_ids = list(
            dict.fromkeys(CHUNK_ID_PATTERN.findall(context))
        )

        answer = enforce_retrieved_citations(answer, retrieved_ids)

        if answer:
            yield answer

    except requests.ConnectionError:
        raise RuntimeError(
            "Cannot reach Ollama. Start it and check that "
            f"'ollama pull {OLLAMA_MODEL}' has been run."
        )


def is_refusal(answer):
    """True if the answer is only the required refusal phrase."""
    return answer.strip().rstrip(".").strip().lower() == REFUSAL.lower()


def enforce_retrieved_citations(answer, retrieved_ids):
    """
    Refuse the answer if it contains any citation
    that was not retrieved.
    """
    if is_refusal(answer):
        return REFUSAL + "."

    cited_ids = CHUNK_ID_PATTERN.findall(answer)

    if any(cid not in retrieved_ids for cid in cited_ids):
        return REFUSAL + "."

    return answer.strip()


def check_answer(answer, retrieved_ids):
    """Check citation IDs and exact refusal format."""
    cited_ids = list(dict.fromkeys(CHUNK_ID_PATTERN.findall(answer)))
    invalid_ids = [c for c in cited_ids if c not in retrieved_ids]
    refused = is_refusal(answer)

    return {
        "refused": refused,
        "cited_ids": cited_ids,
        "invalid_cited_ids": invalid_ids,
        "citations_ok": not invalid_ids and (refused or bool(cited_ids)),
    }


def answer_question(question, resources, top_k=TOP_K, expand=False):
    """Retrieve relevant chunks and generate an answer."""
    start = time.perf_counter()

    chunks = retrieve(
        question,
        resources["model"],
        resources["index"],
        resources["metadata"],
        top_k=top_k,
        expand=expand,
    )

    retrieval_seconds = time.perf_counter() - start
    retrieved_ids = [chunk["chunk_id"] for chunk in chunks]

    answer, error = "", None

    llm_start = time.perf_counter()

    if not chunks:
        answer = REFUSAL + "."
    else:
        try:
            answer = call_llm(
                resources["client"],
                question,
                build_context(chunks),
            )

            answer = normalise_refusal(answer)
            answer = enforce_retrieved_citations(answer, retrieved_ids)

        except Exception as exc:
            error = str(exc)

    if not error and not answer.strip():
        error = "Empty response from model"

    llm_seconds = time.perf_counter() - llm_start

    return {
        "question": question,
        "answer": answer,
        "error": error,
        **check_answer(answer, retrieved_ids),
        "retrieved_ids": retrieved_ids,
        "retrieval_seconds": round(retrieval_seconds, 3),
        "llm_seconds": round(llm_seconds, 3),
        "total_seconds": round(time.perf_counter() - start, 3),
    }


def main():
    print("Loading embedding model and vector index...")

    resources = load_resources()

    print(
        f"\nAsk-a-Care-Resource is ready ({ACTIVE_MODEL}). "
        "Type 'exit' to quit."
    )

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
            print(
                "WARNING: missing or invalid citations. Invalid IDs:",
                result["invalid_cited_ids"],
            )

        print(
            f"Latency: {result['total_seconds']}s "
            f"(retrieval {result['retrieval_seconds']}s, "
            f"LLM {result['llm_seconds']}s)"
        )


if __name__ == "__main__":
    main()
