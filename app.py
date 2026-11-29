import re
from urllib.parse import urlparse

import streamlit as st

from src.answering.answer import GEMINI_MODEL, answer_question, load_resources

CITATION_GROUP = re.compile(r"\[(S\d{3}-\d{3}(?:\s*,\s*S\d{3}-\d{3})*)\]")
CHUNK_ID = re.compile(r"S\d{3}-\d{3}")

st.set_page_config(page_title="Ask-a-Care-Resource", page_icon="🧓")


@st.cache_resource(show_spinner="Loading embedding model and index...")
def get_resources():
    resources = load_resources()
    resources["by_id"] = {c["chunk_id"]: c for c in resources["metadata"]}
    return resources


def link_citations(answer, by_id):
    """Replace [S009-000] tags with numbered links to the source page.

    Returns the new text and an ordered list of (number, chunk) for the Sources list.
    """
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
    "Answers about senior-citizen schemes and services in India, using only 29 "
    "public government sources. Ask in English, Hinglish or Marathi."
)

question = st.text_area(
    "Your question",
    placeholder="e.g. Papa 68 ke hain aur Maharashtra mein rehte hain. Kaunsi pension scheme mil sakti hai?",
    height=90,
)

if st.button("Ask", type="primary") and question.strip():
    with st.spinner("Searching sources and writing an answer..."):
        result = answer_question(question.strip(), resources)

    if result["error"]:
        st.error(f"Could not generate an answer: {result['error']}")
    else:
        if result["refused"]:
            st.info(result["answer"])
        else:
            text, sources = link_citations(result["answer"], resources["by_id"])
            st.markdown(text)

            if sources:
                st.subheader("Sources")
                for number, chunk in sources:
                    site = urlparse(chunk["url"]).netloc
                    st.markdown(f"{number}. **{chunk['title']}** — [{site}]({chunk['url']})")

            if not result["citations_ok"]:
                st.warning(
                    "This answer has missing or invalid citations. Please check it "
                    "against the sources before relying on it."
                )

        st.caption(
            f"Model: {GEMINI_MODEL} | total {result['total_seconds']}s "
            f"(retrieval {result['retrieval_seconds']}s, LLM {result['llm_seconds']}s)"
        )

st.divider()
st.caption(
    "This tool summarises public documents and can be wrong or out of date. "
    "It is not legal or medical advice."
)