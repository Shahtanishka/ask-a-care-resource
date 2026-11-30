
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


CITATION_GROUP = re.compile(
    r"\[(S\d{3}-\d{3}(?:\s*,\s*S\d{3}-\d{3})*)\]"
)
CHUNK_ID = re.compile(r"S\d{3}-\d{3}")


st.set_page_config(
    page_title="Ask-a-Care-Resource",
    page_icon="🧓",
    layout="centered",
)


@st.cache_resource(show_spinner="Loading embedding model and index...")
def get_resources():
    resources = load_resources()
    resources["by_id"] = {
        chunk["chunk_id"]: chunk
        for chunk in resources["metadata"]
    }
    return resources


def link_citations(answer, by_id):
    """Replace chunk citations with numbered links to source pages."""
    numbers = {}
    sources = []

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

    linked_answer = CITATION_GROUP.sub(replace, answer)
    return linked_answer, sources


def show_performance(performance):
    """Display the metrics saved with an individual answer."""
    if not performance:
        return

    st.markdown("**Performance**")

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Retrieval",
        f"{performance['retrieval']:.2f}s",
    )
    col2.metric(
        "Answer generation",
        f"{performance['generation']:.2f}s",
    )
    col3.metric(
        "Total latency",
        f"{performance['total']:.2f}s",
    )

    first_token = performance.get("first_token")

    if first_token is not None:
        st.caption(f"Time to first token: {first_token:.2f}s")


def display_assistant_message(message, by_id):
    """Render a previous or newly generated assistant response."""
    if message.get("error"):
        st.error(message["error"])
        return

    answer = message["content"]

    if message.get("refused"):
        st.info(answer)
    else:
        linked_answer, sources = link_citations(answer, by_id)
        st.markdown(linked_answer)

        if sources:
            st.markdown("**Sources**")

            for number, chunk in sources:
                site = urlparse(chunk["url"]).netloc

                st.markdown(
                    f"{number}. **{chunk['title']}** — "
                    f"[{site}]({chunk['url']})"
                )

        if not message.get("citations_ok", True):
            st.warning(
                "This answer has missing or invalid citations. "
                "Please check it against the sources before relying on it."
            )

    show_performance(message.get("performance"))


# Keep conversation history for the current Streamlit session.
if "messages" not in st.session_state:
    st.session_state.messages = []


resources = get_resources()


# Sidebar
with st.sidebar:
    st.title("Ask-a-Care-Resource")
    st.caption("Senior-citizen schemes and services")

    st.markdown("---")

    st.caption(
        f"Questions in this session: "
        f"{sum(m['role'] == 'user' for m in st.session_state.messages)}"
    )

    if st.button("Clear conversation", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

    st.markdown("---")
    st.caption("Powered by Ollama · gemma3:4b")


# Main page
st.title("Ask-a-Care-Resource")

st.caption(
    "Answers about senior-citizen schemes and services in India, "
    "using 29 public government sources. "
    "Ask in English, Hinglish or Marathi."
)


# Display previous messages.
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        if message["role"] == "user":
            st.markdown(message["content"])
        else:
            display_assistant_message(
                message,
                resources["by_id"],
            )


# Chat input
prompt = st.chat_input(
    "Ask about a senior-citizen scheme or service..."
)


if prompt and prompt.strip():
    question = prompt.strip()

    # Save and display the user's question.
    st.session_state.messages.append({
        "role": "user",
        "content": question,
    })

    with st.chat_message("user"):
        st.markdown(question)

    # Generate the answer.
    with st.chat_message("assistant"):
        start = time.perf_counter()

        try:
            with st.spinner("Searching the sources..."):
                chunks = retrieve(
                    question,
                    resources["model"],
                    resources["index"],
                    resources["metadata"],
                )

            retrieval_seconds = time.perf_counter() - start
            retrieved_ids = [
                chunk["chunk_id"] for chunk in chunks
            ]

            if not chunks:
                answer = "I don't know from these sources."

                performance = {
                    "retrieval": retrieval_seconds,
                    "generation": 0.0,
                    "total": time.perf_counter() - start,
                    "first_token": None,
                }

                message = {
                    "role": "assistant",
                    "content": answer,
                    "refused": True,
                    "citations_ok": True,
                    "performance": performance,
                }

                st.info(answer)
                show_performance(performance)

            else:
                placeholder = st.empty()
                answer = ""
                first_token_seconds = None
                generation_start = time.perf_counter()

                for piece in stream_llm(
                    resources["client"],
                    question,
                    build_context(chunks),
                ):
                    if first_token_seconds is None:
                        first_token_seconds = (
                            time.perf_counter() - generation_start
                        )

                    answer += piece
                    placeholder.markdown(answer)

                generation_seconds = (
                    time.perf_counter() - generation_start
                )

                checks = check_answer(answer, retrieved_ids)

                performance = {
                    "retrieval": retrieval_seconds,
                    "generation": generation_seconds,
                    "total": time.perf_counter() - start,
                    "first_token": first_token_seconds,
                }

                message = {
                    "role": "assistant",
                    "content": answer,
                    "refused": checks["refused"],
                    "citations_ok": checks["citations_ok"],
                    "performance": performance,
                }

                placeholder.empty()

                display_assistant_message(
                    message,
                    resources["by_id"],
                )

            # Save the completed assistant response.
            st.session_state.messages.append(message)

        except Exception as exc:
            error_message = f"Could not generate an answer: {exc}"

            st.error(error_message)

            st.session_state.messages.append({
                "role": "assistant",
                "content": "",
                "error": error_message,
            })


st.divider()

st.caption(
    "This tool summarises public documents and can be wrong or out of date. "
    "It is not legal or medical advice."
)
