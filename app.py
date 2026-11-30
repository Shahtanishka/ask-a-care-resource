import re
import time
from urllib.parse import urlparse

import streamlit as st

from src.answering.answer import (
    build_context,
    check_answer,
    load_resources,
    stream_llm,
)
from src.embeddings.retriever import retrieve

CITATION_GROUP = re.compile(r"\[(S\d{3}-\d{3}(?:\s*,\s*S\d{3}-\d{3})*)\]")
CHUNK_ID = re.compile(r"S\d{3}-\d{3}")

st.set_page_config(page_title="Ask-a-Care-Resource", page_icon="🧓")


@st.cache_resource(show_spinner="Loading embedding model and index...")
def get_resources():
    resources = load_resources()
    resources["by_id"] = {c["chunk_id"]: c for c in resources["metadata"]}
    return resources


def link_citations(answer, by_id):
    """Replace chunk citations with numbered links to the source page."""
    numbers = {}  # source_id -> number
    sources = []  # (number, chunk)

    def replace(match):
        links = []
        for chunk_id in CHUNK_ID.findall(match.group(0)):
            chunk = by_id.get(chunk_id)
            if not chunk:
                continue
            source_id = chunk["source_id"]
            if source_id not in numbers:
                numbers[source_id] = len(numbers) + 1
                sources.append((numbers[source_id], chunk))
            link = f"[[{numbers[source_id]}]]({chunk['url']})"
            if link not in links:
                links.append(link)
        return " ".join(links) if links else match.group(0)

    return CITATION_GROUP.sub(replace, answer), sources


resources = get_resources()

st.title("Ask-a-Care-Resource")
st.caption(
    "Answers about senior-citizen schemes and services in India, using only "
    "29 public government sources. Ask in English, Hinglish or Marathi."
)

question = st.text_area(
    "Your question",
    placeholder="e.g. Papa 68 ke hain aur Maharashtra mein rehte hain. Kaunsi pension scheme mil sakti hai?",
    height=90,
)


def show_performance(retrieval_seconds, generation_seconds, total_seconds, first_token_seconds=None):
    st.markdown("### Performance")
    col1, col2, col3 = st.columns(3)
    col1.metric("Retrieval", f"{retrieval_seconds:.2f}s")
    col2.metric("Answer generation", f"{generation_seconds:.2f}s")
    col3.metric("Total latency", f"{total_seconds:.2f}s")
    if first_token_seconds is not None:
        st.caption(f"Time to first token: {first_token_seconds:.2f}s")


if st.button("Ask", type="primary") and question.strip():
    q = question.strip()
    start = time.perf_counter()

    with st.spinner("Searching the sources..."):
        chunks = retrieve(q, resources["model"], resources["index"], resources["metadata"])
    retrieval_seconds = time.perf_counter() - start
    retrieved_ids = [c["chunk_id"] for c in chunks]

    if not chunks:
        st.info("I don't know from these sources.")
        show_performance(retrieval_seconds, 0.0, time.perf_counter() - start)
    else:
        placeholder = st.empty()
        answer = ""
        first_token_seconds = None
        failed = False
        generation_start = time.perf_counter()

        try:
            for piece in stream_llm(resources["client"], q, build_context(chunks)):
                if first_token_seconds is None:
                    first_token_seconds = time.perf_counter() - generation_start
                answer += piece
                placeholder.markdown(answer)
        except Exception as exc:
            failed = True
            placeholder.empty()
            st.error(f"Could not generate an answer: {exc}")

        if not failed:
            checks = check_answer(answer, retrieved_ids)

            if checks["refused"]:
                placeholder.info(answer)
            else:
                linked, sources = link_citations(answer, resources["by_id"])
                placeholder.markdown(linked)

                if sources:
                    st.subheader("Sources")
                    for number, chunk in sources:
                        site = urlparse(chunk["url"]).netloc
                        st.markdown(f"{number}. **{chunk['title']}** — [{site}]({chunk['url']})")

                if not checks["citations_ok"]:
                    st.warning(
                        "This answer has missing or invalid citations. "
                        "Please check it against the sources before relying on it."
                    )

            show_performance(
                retrieval_seconds,
                time.perf_counter() - generation_start,
                time.perf_counter() - start,
                first_token_seconds,
            )

st.divider()
st.caption(
    "This tool summarises public documents and can be wrong or out of date. "
    "It is not legal or medical advice."
)