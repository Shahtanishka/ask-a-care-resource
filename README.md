# Ask-a-Care-Resource

A retrieval-augmented generation (RAG) assistant that answers questions about senior-citizen schemes and services in India, with a focus on Maharashtra.

It uses **29 public government sources**, retrieves relevant passages, generates answers using a locally running language model, and provides source citations. When the retrieved sources do not contain enough information, it should respond with:

> I don't know from these sources

The project focuses not only on building a working RAG application, but also on evaluating retrieval quality, answer quality, citation behaviour, and failure cases.

## Features

- Answers questions about senior-citizen schemes and services in India.
- Supports English, Hinglish, and Marathi queries.
- Retrieves relevant passages using multilingual embeddings and FAISS.
- Generates answers using Ollama locally (`gemma3:4b`).
- Provides citations linked to the original source documents.
- Checks whether cited chunk IDs were present in the retrieved context.
- Attempts to refuse questions that cannot be answered from the available sources.
- Maintains chat history within the active Streamlit session.
- Allows users to clear the current conversation.
- Includes a Streamlit interface and a terminal interface.
- Includes retrieval evaluation, answer-generation evaluation, and a chunk-size experiment.

## Streamlit interface

The application provides a chat-style interface built with Streamlit.

- Uses `st.chat_input` for entering questions.
- Displays previous questions and answers in conversation order.
- Maintains conversation history using `st.session_state`.
- Retains citations, source links, and performance metrics for previous answers.
- Provides a Clear conversation button to reset the current chat.

Chat history is maintained only within the active Streamlit session. It is not stored permanently in a database or file, so conversations are not intended to persist across separate sessions.

## Technology stack

| Component | Technology |
|---|---|
| Language | Python |
| Document extraction | pypdf, BeautifulSoup |
| Embeddings | intfloat/multilingual-e5-small |
| Vector search | FAISS |
| Language model | Ollama - gemma3:4b |
| Backend / RAG pipeline | Python |
| User interface | Streamlit |
| Evaluation | Custom Python evaluation scripts |

## Project setup

### Prerequisites

- Python 3.10 or later
- Git
- Ollama for local answer generation

### 1. Clone the repository

```powershell
git clone https://github.com/Shahtanishka/ask-a-care-resource.git
cd ask-a-care-resource
```

### 2. Create and activate a virtual environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install dependencies

```powershell
pip install -r requirements.txt
```

### 4. Install and start Ollama

Install Ollama from:

https://ollama.com/

Download the model:

```powershell
ollama pull gemma3:4b
```

Make sure Ollama is running. Its default local API endpoint is:

```text
http://localhost:11434/api/generate
```

### 5. Configure environment variables

Create a `.env` file in the project root:

```env
OLLAMA_MODEL=gemma3:4b
OLLAMA_URL=http://localhost:11434/api/generate
```

### 6. Run the application

Start the Streamlit interface:

```powershell
streamlit run app.py
```

Alternatively, use the terminal interface:

```powershell
python -m src.answering.answer
```

The FAISS index and metadata are included in the repository, so you do not need to rebuild the index for a normal application run.

## How it works

1. **Ingestion:** Public government webpages and PDF documents are downloaded or collected.
2. **Extraction:** Text is extracted from PDFs and HTML pages, preserving useful headings and document structure.
3. **Chunking:** Extracted text is divided into overlapping chunks, with source and section metadata.
4. **Embedding:** Each chunk is converted into a multilingual vector using `multilingual-e5-small`.
5. **Retrieval:** FAISS retrieves the five most relevant chunks for a question.
6. **Answer generation:** The retrieved passages are provided to the local Gemma model. The model is instructed to answer only from these passages.
7. **Citation validation:** The application checks whether cited chunk IDs occur in the retrieved context.
8. **Response:** The answer is displayed with source citations, or the required refusal phrase when appropriate. The Streamlit interface retains the conversation in session state so previous questions and answers remain visible during the active session.

## Design choices

### Ingestion and extraction

- `pypdf` is used to extract PDF text page by page.
- BeautifulSoup is used for HTML extraction, including headings, paragraphs, list items, and table rows.
- Repeated headers and page numbers are removed where possible.
- Each extracted chunk retains metadata such as source ID, title, URL, section, and page number.

### Chunking

The retained configuration is:

| Parameter | Value |
|---|---:|
| Chunk size | 225 words |
| Chunk overlap | 40 words |

The goal is to keep related scheme information, such as eligibility and benefits, together while preserving context near chunk boundaries.

### Embeddings and vector search

- Model: `intfloat/multilingual-e5-small`
- Document embeddings use the `passage:` prefix.
- Query embeddings use the `query:` prefix.
- Embeddings are normalised.
- FAISS uses `IndexFlatIP`, which performs inner-product search on normalised vectors.
- The application retrieves the top five chunks by default.

The multilingual embedding model was selected because questions may be asked in English, Hinglish, or Marathi, while many source documents are in English.

### Answer generation

The application uses `gemma3:4b` through Ollama, running locally.

The generation configuration includes:

- Temperature: 0
- Context window: 4096 tokens
- Maximum output tokens: 800
- Model keep-alive: 30 minutes

The system prompt instructs the model to:

- Use only retrieved passages.
- Avoid unsupported facts, amounts, dates, and phone numbers.
- Cite factual claims using retrieved chunk IDs.
- Identify the relevant scheme or service clearly.
- Distinguish schemes that pay individuals from programmes that fund implementing organisations.
- Return the exact refusal phrase when the sources do not answer the question.

A post-processing rule converts a response containing the refusal phrase into the exact refusal. This prevents contradictory answer-plus-refusal responses from being displayed. It is a design trade-off: a partially informative answer containing that phrase may also be converted into a refusal.

Citation ID validation checks whether citations belong to the retrieved context. This does not independently prove that a cited passage supports the associated claim.

## Corpus: 29 public sources

The corpus contains 29 public sources covering pension schemes, senior-citizen welfare, healthcare, financial services, helplines, legal provisions, and grievance services.

| ID | Source | URL |
|---|---|---|
| S001 | Maintenance and Welfare of Parents and Senior Citizens Act, 2007 | https://indiacode.gov.in/server/api/core/bitstreams/467eed4e-4e94-4fd8-9f5e-b6e81c9641a9/content |
| S002 | IGNOAPS - UMANG page | https://web.umang.gov.in/landing/scheme/detail/nsap-indira-gandhi-national-old-age-pension-scheme_nsap-ignoaps.html |
| S003 | National Policy for Older Persons, 1999 | https://durwo6bhtjtqt.cloudfront.net/wp-content/uploads/2025/11/National-Policy-for-Older-Persons-Year-1999.pdf |
| S005 | NSAP guidelines repository | https://nsap.dord.gov.in/circular.do?method=showguidlines |
| S006 | NSAP continuation and renaming, 2026–27 to 2030–31 | https://www.pmindia.gov.in/en/news_updates/cabinet-approves-continuation-of-the-national-social-assistance-programme-for-five-years-from-2026-27-to-2030-31/ |
| S008 | Sanjay Gandhi Niradhar Anudan Yojana | https://sjsa.maharashtra.gov.in/en/scheme/sanjay-gandhi-niradhar-anudan-yojana/ |
| S009 | Shravan Bal Seva Rajya Nivruttivetan Yojana | https://sjsa.maharashtra.gov.in/en/scheme/shravan-bal-rajya-nivruttivetan-yojana/ |
| S010 | Atal Pension Yojana | https://pfrda.org.in/en/web/pfrda/schemes/atal-pension-yojana |
| S011 | Elderline 14567 FAQs | https://nisd.gov.in/FAQ/FAQ_Elderline.pdf |
| S012 | Senior Citizens Policy Implementation Scheme, Maharashtra | https://socialwelfare.maharashtra.gov.in/en/scheme/senior-citizens-policy-implementation-scheme/ |
| S013 | National emergency and public helpline directory | https://www.india.gov.in/directory/helpline |
| S014 | Mukhyamantri Vayoshree Yojana guidelines | https://www.govtschemes.in/sites/default/files/2024-08/Maharashtra%20Mukhyamantri%20Vyoshree%20Yojana%20Guidelines.pdf |
| S015 | Mukhyamantri Vayoshree Yojana | https://sjsa.maharashtra.gov.in/en/scheme/chief-minister-vayoshree-scheme/ |
| S016 | Senior Citizens' Savings Scheme - India Post | https://www.indiapost.gov.in/banking-services/savings |
| S017 | Senior Citizens' Savings Scheme Rules, 2019 | https://www.nsiindia.gov.in/writereaddata/SchemeRules/SeniorCitizensSavingsSchemeRule.pdf |
| S018 | Income tax provisions for senior citizens | https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-2 |
| S019 | RBI directions on term deposits | https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13157&Mode=0 |
| S020 | Reverse mortgage loans - RBI FAQs | https://www.rbi.org.in/CommonPerson/english/Scripts/FAQs.aspx?Id=701 |
| S021 | Ayushman Bharat PM-JAY overview | https://www.pib.gov.in/PressReleasePage.aspx?PRID=2313393&lang=1&reg=48 |
| S022 | Ayushman Vay Vandana enrolment process | https://cdnbbsr.s3waas.gov.in/s3169779d3852b32ce8b1a1724dbf5217d/uploads/2024/11/20241104222942183.pdf |
| S023 | National Programme for Health Care of the Elderly | https://www.dghs.mohfw.gov.in/national-programme-for-the-health-care-of-the-elderly.php |
| S025 | Standard Treatment Guidelines for Dementia | https://www.clinicalestablishments.mohfw.gov.in/sites/default/files/standard-treatment-guidelines/606.pdf |
| S026 | AVYAY scheme overview | https://www.dosje.gov.in/schemes-and-services/atal-vayo-abhyuday-yojana-avyay/ |
| S027 | Integrated Programme for Senior Citizens | https://www.dosje.gov.in/schemes-and-services/integrated-programme-for-senior-citizens-ipsrc/ |
| S029 | Maharashtra State Policy for Senior Citizens, 2013 | https://cdnbbsr.s3waas.gov.in/s3b090409688550f3cc93f4ed88ec6cafb/uploads/2025/01/202501061471716819.pdf |
| S030 | Maharashtra emergency contact numbers | https://rnr.maharashtra.gov.in/en/ |
| S031 | Indian Railways senior citizen concession | https://contents.irctc.co.in/en/Senior_Citizen_Concession.pdf |
| S033 | Aadhaar enrolment and update: supporting documents | https://backend.uidai.gov.in/get/files/media/document/2026-06/List_of_Supporting_Document_for_Aadhaar_Enrolment_and_Update.pdf |
| S035 | Aaple Sarkar grievance portal, Maharashtra | https://grievances.maharashtra.gov.in/en |

Some pages required manual collection or had extraction limitations. In particular, the UMANG page was JavaScript-rendered, and the SCSS rules PDF was downloaded manually after an SSL certificate-chain issue.

## Evaluation methodology

I implemented a custom evaluation approach instead of relying on an external framework such as RAGAS or DeepEval.

The evaluation dataset contains 35 hand-written questions:

- 30 answerable questions.
- 5 unanswerable questions.
- Questions in English, Hinglish, and Marathi.
- Expected source IDs for answerable questions.
- Informal and multilingual question variations.

### Retrieval metrics

- **Recall@K:** Measures whether at least one expected source appears in the top K retrieved results.
- **MRR (Mean Reciprocal Rank):** Measures how highly the first expected source is ranked.

Because some source documents are large, retrieval was evaluated at source level rather than requiring an exact chunk match.

### Answer-quality checks

- **Strict refusal:** The response contains only the required refusal phrase.
- **Lenient refusal:** The required refusal phrase appears anywhere in the response.
- **False refusal:** An answerable question receives a refusal.
- **Citation validity:** Cited chunk IDs are checked against the retrieved context.
- **Expected-source citation:** Checks whether an answer cites at least one expected source.
- **Faithfulness:** A claim-level manual review is used to inspect whether cited passages support generated claims. No aggregate faithfulness score is reported.
- **Latency:** Retrieval and generation time are measured separately.

Citation ID validity is not the same as semantic citation correctness. A citation can refer to a retrieved chunk without actually supporting the claim.

## Retrieval results

The following retrieval benchmark was run on 30 answerable questions using the 574-chunk index.

| Metric | Result |
|---|---:|
| Recall@1 | 0.900 |
| Recall@3 | 0.933 |
| Recall@5 | 0.967 |
| Recall@10 | 0.967 |
| MRR | 0.919 |

### Retrieval by language

| Language | Questions | Recall@1 | Recall@5 | MRR |
|---|---:|---:|---:|---:|
| English | 23 | 0.957 | 1.000 | 0.971 |
| Hinglish | 4 | 0.500 | 0.750 | 0.562 |
| Marathi | 3 | 1.000 | 1.000 | 1.000 |

The Hinglish and Marathi groups are small. These results describe this particular evaluation dataset and should not be interpreted as general language-performance estimates.

### Query expansion comparison

An exploratory query-expansion run produced the following results:

| Metric | Dense only | With query expansion |
|---|---:|---:|
| Recall@1 | 0.900 | 0.900 |
| Recall@5 | 0.967 | 0.967 |
| Recall@10 | 0.967 | 1.000 |
| MRR | 0.919 | 0.925 |

Query expansion is disabled by default. It was explored after observing retrieval failures in the evaluation set, so the apparent improvement may be optimistic. It also increased scores for some unanswerable questions and did not consistently improve ranking.

## Chunk-size experiment

I compared two chunking configurations while keeping the source documents, exclusions, embedding model, vector search method, and evaluation questions unchanged.

| Metric | 225 words / 40 overlap | 150 words / 30 overlap |
|---|---:|---:|
| Recall@1 | 0.900 | 0.900 |
| Recall@3 | 0.933 | 0.933 |
| Recall@5 | 0.967 | 0.967 |
| Recall@10 | 0.967 | 0.967 |
| MRR | 0.9194 | 0.9178 |

**Result:** Smaller chunks did not improve retrieval in this experiment. The MRR difference was very small, so I retained the original 225-word chunk size and 40-word overlap.

Chunk IDs differed between configurations, so comparison was performed at source level.

## Ollama answer-generation evaluation

The answer-generation pipeline was evaluated using the 35-question dataset with the local `gemma3:4b` model through Ollama.

One question encountered an HTTP 400 error and was excluded from answer-quality scoring.

### Results

| Metric | Result |
|---|---:|
| Successful generations | 34/35 |
| Strict refusal accuracy | 3/5 (60%) |
| Lenient refusal accuracy | 3/5 (60%) |
| False refusals on answerable questions | 1/29 (3.4%) |
| Citation ID validity | 34/34 (100%) |
| Answered questions citing an expected source | 27/28 (96.4%) |
| Median latency | 31.439 seconds |
| Maximum latency | 73.094 seconds |

### Observations

1. **Refusal handling needs improvement:** The model correctly refused 3 of 5 unanswerable questions. Q31 and Q34 demonstrate cases where unsupported information was presented instead of the required refusal.

2. **A false refusal occurred:** Q13 was answerable, but the model refused despite the expected information being retrieved.

3. **Citation IDs were structurally valid:** All 34 successful responses used citation IDs present in the retrieved context. However, this does not guarantee that every cited passage supports the associated claim.

4. **Hinglish retrieval needs improvement:** Q23 failed to retrieve the expected Elderline passages for a question asking how a senior citizen could get pension guidance from home.

5. **Generation latency varied:** Successful generations had a median latency of 31.439 seconds and a maximum of 73.094 seconds on the local setup.

The HTTP 400 failure for Q14 was excluded from answer-quality metrics because no answer was generated.

## Failure analysis and improvement areas

The evaluation highlighted the following cases for further investigation:

| Question | Observed issue | Improvement area |
|---|---|---|
| Q04 | The answer included unrelated Shravan Bal information before explaining the APY joining age limit. | Improve answer relevance and prevent unrelated scheme information from being included. |
| Q23 | A Hinglish pension-guidance question returned an incorrect helpline number because the expected Elderline passages were not retrieved in the top five. | Improve Hinglish retrieval for Elderline 14567. |
| Q31 | The answer did not adequately refuse a question asking for exact current pension amounts across all Maharashtra schemes. | Enforce refusal when the question asks for unsupported comprehensive current figures. |
| Q34 | A grievance-response timeline was presented as a guaranteed pension application processing time. | Distinguish grievance timelines from pension approval timelines. |
| Q19 | Historical railway concession rates were mixed with the later withdrawal of concessions without clearly distinguishing the two. | Distinguish historical concession rates from current policy. |
| Q14 | The expected reverse-mortgage source was retrieved, but Ollama returned an HTTP 400 error during generation. | Diagnose and fix the Ollama HTTP 400 error. |

These cases show that retrieval quality, answer relevance, refusal behaviour, and API reliability need to be considered separately when evaluating a RAG system.

## Limitations and next steps

- Hinglish retrieval performed less consistently than English retrieval in the retrieval evaluation.
- Exact scheme names, phone numbers, and financial amounts can be difficult to retrieve using dense embeddings alone.
- Some PDF text extraction was corrupted, particularly the Marathi text in S029 and part of S011.
- A retrieved citation ID does not guarantee that the cited passage supports the claim.
- A small local model can ignore instructions, repeat facts, introduce unrelated information, or generate incorrect citations.
- Post-processing can correct some output-format failures but cannot independently establish factual correctness.
- Local generation latency is relatively high on CPU hardware.
- Government source pages and scheme rules may change over time.
- The unanswerable-question set is small, so refusal accuracy should be interpreted cautiously.

### Possible improvements

- Improve Hinglish query handling and retrieval for helpline-related questions.
- Improve refusal behaviour for questions requiring unsupported or comprehensive information.
- Strengthen answer relevance so the model addresses the actual question and scheme.
- Add hybrid retrieval using BM25 and dense embeddings.
- Evaluate a reranker for improving top-five retrieval quality.
- Re-extract corrupted PDFs using an alternative PDF extraction library.
- Store source last-verified dates.
- Expand answer evaluation with manual claim-level faithfulness checks.
- Investigate the Ollama HTTP 400 error and generation latency.

## AI tools used

- **Claude:** Assisted with code review, implementation, and debugging.
- **ChatGPT:** Assisted with troubleshooting, experiment analysis, answer evaluation, and documentation.

## Running evaluation scripts

Run the retrieval evaluation:

```powershell
python -m src.evaluation.evaluate
```

Run answer-generation evaluation using Ollama:

```powershell
python -m src.evaluation.evaluate_answers
```

Rebuild the corpus and index when needed:

```powershell
python -m src.ingestion.downloader
python -m src.ingestion.extractor
python -m src.ingestion.chunker
python -m src.embeddings.indexer
```

Evaluation results are written under `data/evaluation/`.

## Time taken

Approximately 14-15 hours, including data collection, preprocessing, RAG pipeline development, evaluation, debugging, documentation, and Streamlit UI development.