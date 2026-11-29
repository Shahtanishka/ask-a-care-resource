# Ask-a-Care-Resource

A small RAG assistant for families caring for an older parent in India (focus: Maharashtra). It answers from 29 public government sources, cites them with links, and says "I don't know from these sources" when the corpus has no answer. The main goal was to measure how well it works, including where it fails.

## Run it

Create a `.env` file first (never commit it):

```env
GEMINI_API_KEY=your_key
GEMINI_MODEL=[model you used for the evaluation]
```

```bash
pip install -r requirements.txt
streamlit run app.py
```

The search index is committed (574 chunks), so no rebuild is needed. Other commands:

```bash
python -m src.answering.answer                      # terminal version
python -m src.evaluation.evaluate                   # retrieval metrics
python -m src.evaluation.evaluate --expand          # retrieval with query expansion
python -m src.evaluation.evaluate_answers --resume  # answer metrics (uses Gemini quota)
python -m src.ingestion.downloader && python -m src.ingestion.extractor
python -m src.ingestion.chunker && python -m src.embeddings.indexer   # rebuild from scratch
python experiments/experiment_chunker.py && python experiments/run_experiment.py
```

## Design choices

- **Ingestion:** `pypdf` for PDFs (page by page), BeautifulSoup for HTML (headings, paragraphs, list items, table rows). Repeated headers and page numbers are removed. Each chunk keeps source ID, title, URL, section and page.
- **Chunking:** 225 words with 40 words of overlap. This keeps a scheme's eligibility and benefit together in one chunk, and the overlap protects facts that fall near a boundary.
- **Embeddings and search:** `intfloat/multilingual-e5-small`, chosen because questions may be in Hinglish or Marathi while the documents are mostly English. FAISS `IndexFlatIP` on normalised vectors, top 5 chunks. Title and section are added to the text that is embedded, not to the stored text, so citations stay clean.
- **Excluded from the index (kept in `chunks.jsonl`):** S029, because pypdf garbled its Marathi font, and S027-002 onward, a long address table that crowded out other results.
- **Answering:** Gemini at temperature 0, using only the retrieved passages. The prompt requires a citation per claim, an exact refusal phrase, no invented numbers or amounts, and a distinction between schemes that pay individuals and schemes that fund implementing agencies. Code checks that every cited ID was actually retrieved. The UI turns citations into numbered links to the source pages.
- **Evaluation:** 35 hand-written questions (30 answerable, 5 unanswerable; English, Hinglish, Marathi) with expected sources.
  - Retrieval: recall@k and MRR. A hit is any expected source in the top k. Because some sources are very large, a source-level hit is easier for them.
  - Answers: refusal rate on unanswerable questions (strict = exactly the refusal phrase; lenient = phrase appears anywhere), false refusals on answerable ones, and citation validity (cited IDs were retrieved, and a non-refusal cites something).
  - Faithfulness: checked by hand on [N] answers. There is no automated faithfulness score.

## Corpus (29 sources)

| ID | Source | URL |
|---|---|---|
| S001 | Maintenance and Welfare of Parents and Senior Citizens Act, 2007 | https://indiacode.gov.in/server/api/core/bitstreams/467eed4e-4e94-4fd8-9f5e-b6e81c9641a9/content |
| S002 | IGNOAPS (UMANG page, copied manually: JavaScript-rendered) | https://web.umang.gov.in/landing/scheme/detail/nsap-indira-gandhi-national-old-age-pension-scheme_nsap-ignoaps.html |
| S003 | National Policy for Older Persons, 1999 | https://durwo6bhtjtqt.cloudfront.net/wp-content/uploads/2025/11/National-Policy-for-Older-Persons-Year-1999.pdf |
| S005 | NSAP guidelines repository | https://nsap.dord.gov.in/circular.do?method=showguidlines |
| S006 | NSAP continuation and renaming, 2026–27 to 2030–31 | https://www.pmindia.gov.in/en/news_updates/cabinet-approves-continuation-of-the-national-social-assistance-programme-for-five-years-from-2026-27-to-2030-31/ |
| S008 | Sanjay Gandhi Niradhar Anudan Yojana | https://sjsa.maharashtra.gov.in/en/scheme/sanjay-gandhi-niradhar-anudan-yojana/ |
| S009 | Shravan Bal Seva Rajya Nivruttivetan Yojana | https://sjsa.maharashtra.gov.in/en/scheme/shravan-bal-rajya-nivruttivetan-yojana/ |
| S010 | Atal Pension Yojana | https://pfrda.org.in/en/web/pfrda/schemes/atal-pension-yojana-apy |
| S011 | Elderline 14567 FAQs | https://nisd.gov.in/FAQ/FAQ_Elderline.pdf |
| S012 | Senior Citizens Policy Implementation Scheme, Maharashtra | https://socialwelfare.maharashtra.gov.in/en/scheme/senior-citizens-policy-implementation-scheme/ |
| S013 | National emergency and public helpline directory | https://www.india.gov.in/directory/helpline |
| S014 | Mukhyamantri Vayoshree Yojana guidelines | https://www.govtschemes.in/sites/default/files/2024-08/Maharashtra%20Mukhyamantri%20Vyoshree%20Yojana%20Guidelines.pdf |
| S015 | Mukhyamantri Vayoshree Yojana | https://sjsa.maharashtra.gov.in/en/scheme/chief-minister-vayoshree-scheme/ |
| S016 | Senior Citizens' Savings Scheme (India Post) | https://www.indiapost.gov.in/banking-services/savings |
| S017 | Senior Citizens' Savings Scheme Rules, 2019 (downloaded manually: SSL chain error) | https://www.nsiindia.gov.in/writereaddata/SchemeRules/SeniorCitizensSavingsSchemeRule.pdf |
| S018 | Income tax provisions for senior citizens | https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-2 |
| S019 | RBI directions on term deposits | https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13157&Mode=0 |
| S020 | Reverse mortgage loans, RBI FAQs | https://www.rbi.org.in/CommonPerson/english/Scripts/FAQs.aspx?Id=701 |
| S021 | Ayushman Bharat PM-JAY overview | https://www.pib.gov.in/PressReleasePage.aspx?PRID=2313393&lang=1&reg=48 |
| S022 | Ayushman Vay Vandana enrolment process | https://cdnbbsr.s3waas.gov.in/s3169779d3852b32ce8b1a1724dbf5217d/uploads/2024/11/20241104222942183.pdf |
| S023 | National Programme for Health Care of the Elderly | https://www.dghs.mohfw.gov.in/national-programme-for-the-health-care-of-the-elderly.php |
| S025 | Standard Treatment Guidelines for Dementia | https://www.clinicalestablishments.mohfw.gov.in/sites/default/files/standard-treatment-guidelines/606.pdf |
| S026 | AVYAY scheme overview | https://www.dosje.gov.in/schemes-and-services/atal-vayo-abhyuday-yojana-avyay/ |
| S027 | Integrated Programme for Senior Citizens | https://www.dosje.gov.in/schemes-and-services/integrated-programme-for-senior-citizens-ipsrc/ |
| S029 | Maharashtra State Policy for Senior Citizens, 2013 (not indexed) | https://cdnbbsr.s3waas.gov.in/s3b090409688550f3cc93f4ed88ec6cafb/uploads/2025/01/202501061471716819.pdf |
| S030 | Maharashtra emergency contact numbers | https://rnr.maharashtra.gov.in/en/ |
| S031 | Indian Railways senior citizen concession | https://contents.irctc.co.in/en/Senior_Citizen_Concession.pdf |
| S033 | Aadhaar enrolment and update: supporting documents | https://backend.uidai.gov.in/get/files/media/document/2026-06/List_of_Supporting_Document_for_Aadhaar_Enrolment_and_Update.pdf |
| S035 | Aaple Sarkar grievance portal, Maharashtra | https://grievances.maharashtra.gov.in/en |

## Experiment

Chunk size 225/40 vs 150/30 words (size and overlap changed together), with the same sources, exclusions, embedding model and questions.

| Metric | 225/40 | 150/30 |
|---|---:|---:|
| Recall@1 | 0.900 | 0.900 |
| Recall@3 | 0.933 | 0.933 |
| Recall@5 | 0.967 | 0.967 |
| Recall@10 | 0.967 | 0.967 |
| MRR | 0.9194 | 0.9178 |

**Result:** no meaningful difference. Smaller chunks did not help, which went against my expectation that tighter chunks would improve matching. With 30 questions, a 0.0016 MRR gap is noise, so I kept 225/40. Both configurations miss the same Hinglish question (Q23). Chunk IDs differ between the two chunk sets, so I compared at source level.

## Results

### Retrieval (30 answerable questions, 574-chunk index)

| Setting | Recall@1 | Recall@5 | Recall@10 | MRR | Misses in top 10 |
|---|---:|---:|---:|---:|---|
| Dense only (default) | 0.900 | 0.967 | 0.967 | 0.919 | Q23 |
| + query expansion | 0.900 | 0.967 | 1.000 | 0.925 | none |

| Language | n | Recall@1 | Recall@5 | MRR |
|---|---:|---:|---:|---:|
| English | 23 | 0.957 | 1.000 | 0.971 |
| Hinglish | 4 | 0.500 | 0.750 | 0.562 |
| Marathi | 3 | 1.000 | 1.000 | 1.000 |

Hinglish and Marathi groups are tiny, so these describe this question set only and are not a claim about the languages.

### Answer quality (Gemini `[model]`, [N] of 35 questions completed)

| Metric | Result |
|---|---|
| Correct refusal on unanswerable, strict (exact phrase) | [X/5] |
| Correct refusal on unanswerable, lenient (phrase anywhere) | [X/5] |
| False refusals on answerable | [X/30] (of which retrieval missed top 5: [Y]) |
| Valid citations (all answers) | [X/N] |
| Answered and cites an expected source | [X/N] |
| Latency, median / max | [X]s / [Y]s |
| Faithful on hand-checked sample | [X of N] |

### Observations

1. **Removing garbled sources helped more than any retrieval tweak.** Excluding S029 raised MRR from 0.889 to 0.919 and cut top-10 misses from two to one (aggregate numbers only; I did not save per-question files for the earlier run). Garbled chunks still scored as "close" to Maharashtra queries and pushed out the right source.
2. **Query expansion looked like a win but mostly was not.** I tuned it after seeing Q23 fail, so any gain is optimistic. Before the S029 fix it rescued Q21 and Q23. After the fix its MRR gain is small (0.919 vs 0.925), it lowers English recall@1 (0.957 to 0.913) and raises scores for unanswerable questions. It is off by default.
3. **A similarity threshold cannot decide when to refuse.** Top-1 scores for answerable (min 0.834) and unanswerable (max 0.868) questions overlap, so refusal depends on the prompt. [Add the refusal result from the table above.]
4. **Where it fails: the Hinglish helpline question (Q23).** Retrieval misses all three Elderline sources, so the model refuses, which is correct given what it saw but wrong for the user. The English version of the same question retrieves Elderline at ranks 1 and 2.
5. **Faithful is not the same as helpful.** For "schemes for my aaji ajoba" the answer listed AVYAY's components accurately, but they fund implementing agencies, not individuals, and calling AVYAY the "primary scheme" was unsupported by the source. I added a prompt rule separating the two.
6. **Operational findings.** My first output-token cap truncated answers because thinking tokens count against it; the citation check caught it. Latency ranged from about 4s to 55s on the free tier. The daily quota (20 requests per model) interrupted the full evaluation, so [state: one model, or which models were mixed].

### Worst answers

[Fill in your five worst from `answers.jsonl`: question ID, what went wrong, whether the cause was retrieval, the prompt, or the model.]

## Limitations and next steps

- Hinglish queries retrieve worse than English ones. Next: have the LLM rewrite the query into English before retrieval.
- Exact phone numbers and scheme names are hard for embeddings alone. Next: hybrid search (BM25 + dense) and a reranker.
- S029 and the Hindi half of S011 have garbled text from `pypdf`. Next: re-extract with PyMuPDF.
- Sources change over time. Next: store a last-verified date per source.
- The refusal check is exact-match, so a refusal with extra text counts as not refused under the strict metric.

## AI tools used

- **Claude:** reviewed my ingestion code and extractor, wrote first drafts of the retrieval, answering, evaluation and Streamlit scripts, and helped debug (API errors, quota limits, truncated answers). I ran each script, read the outputs, and changed things when results looked wrong, for example removing a query-expansion rule I had tuned on one failing question and excluding two sources that hurt retrieval.
- **ChatGPT:** helped investigate extraction problems on specific pages, review the chunking experiment, and edit the README.
- **Mine:** I chose the corpus and sources, wrote all 35 evaluation questions and their expected sources, ran the chunk-size experiment, decided what to exclude from the index, and checked answers against the source chunks by hand.

I can explain and modify any file in this repo.

## Time spent

## Time spent

About 10-14 hours over three days (27 to 30 Nov), more than the 4 to 6 suggested. Extra time went on data cleaning (garbled PDF text, excluded sources), repeated evaluation runs, and Gemini API quota and model issues.