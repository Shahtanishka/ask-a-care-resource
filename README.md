# Ask-a-Care-Resource

A small retrieval-augmented (RAG) assistant that answers questions from families caring for an ageing parent in India (Maharashtra focus), using a hand-checked corpus of public government sources. The goal is not just to build it but to measure how well it works.

**Status (honest):** ingestion is done (fetch, extract, quality report). Chunking, retrieval, answering with citations, the evaluation set, metrics and the experiment are **not built yet**. Sections marked `[TODO]` will be filled in as they are completed.

## How to run

```bash
python -m venv venv
venv\Scripts\activate            # Windows (use: source venv/bin/activate on macOS/Linux)
pip install requests beautifulsoup4 pypdf

python -m src.ingestion.downloader   # downloads every source in data/sources.csv into data/raw/
python -m src.ingestion.extractor    # extracts text and writes data/extraction_report.csv
```

`data/raw/` is git-ignored (about 20 MB of third-party documents). The downloader recreates it from `data/sources.csv`. It skips files already present, so a re-run only retries what is missing.

**Two sources are added by hand** because automatic download does not work:

- **S002** (old-age pension scheme page): the page content is built by JavaScript, so `requests` only receives an empty shell. I copied the visible text by hand on 2026-11-28 and saved it as `data/raw/S002.*` `[CONFIRM file type]`.
- **S017** (SCSS Rules 2019 PDF): the server does not send its intermediate SSL certificate, so Python rejects the connection (`CERTIFICATE_VERIFY_FAILED`) although a browser opens it fine. I downloaded it by hand. I chose not to disable certificate verification in code.

## Corpus

29 public sources (central and Maharashtra), listed with every URL below. Choice of corpus: India, because that is where the questions would come from. Coverage: the Maintenance and Welfare of Parents and Senior Citizens Act 2007, central and state pensions, helplines, health schemes, savings and tax, care homes, dementia, ID documents.

| ID | Source | Type | Level | URL |
|----|--------|------|-------|-----|
| S001 | Maintenance and Welfare of Parents and Senior Citizens Act, 2007 | PDF | Central | https://indiacode.gov.in/server/api/core/bitstreams/467eed4e-4e94-4fd8-9f5e-b6e81c9641a9/content |
| S002 | IGNOAPS – UMANG scheme page (copied by hand) | HTML | Central | https://web.umang.gov.in/landing/scheme/detail/nsap-indira-gandhi-national-old-age-pension-scheme_nsap-ignoaps.html |
| S003 | National Policy for Older Persons, 1999 | PDF | Central | https://durwo6bhtjtqt.cloudfront.net/wp-content/uploads/2025/11/National-Policy-for-Older-Persons-Year-1999.pdf |
| S005 | NSAP – Guidelines Repository | HTML | Central | https://nsap.dord.gov.in/circular.do?method=showguidlines |
| S006 | NSAP continuation and renaming, 2026–27 to 2030–31 | HTML | Central | https://www.pmindia.gov.in/en/news_updates/cabinet-approves-continuation-of-the-national-social-assistance-programme-for-five-years-from-2026-27-to-2030-31/ |
| S008 | Sanjay Gandhi Niradhar Anudan Yojana | HTML | State | https://sjsa.maharashtra.gov.in/en/scheme/sanjay-gandhi-niradhar-anudan-yojana/ |
| S009 | Shravan Bal Seva Rajya Nivruttivetan Yojana | HTML | State | https://sjsa.maharashtra.gov.in/en/scheme/shravan-bal-rajya-nivruttivetan-yojana/ |
| S010 | Atal Pension Yojana (APY) | HTML | Central | https://pfrda.org.in/en/web/pfrda/schemes/atal-pension-yojana-apy |
| S011 | Elderline 14567 – FAQs | PDF | Central | https://nisd.gov.in/FAQ/FAQ_Elderline.pdf |
| S012 | Senior Citizens Policy Implementation Scheme – Maharashtra | HTML | State | https://socialwelfare.maharashtra.gov.in/en/scheme/senior-citizens-policy-implementation-scheme/ |
| S013 | National Emergency and Public Helpline Directory | HTML | Central | https://www.india.gov.in/directory/helpline |
| S014 | Mukhyamantri Vayoshree Yojana – contacts (unofficial copy) | PDF | State | https://www.govtschemes.in/sites/default/files/2024-08/Maharashtra%20Mukhyamantri%20Vyoshree%20Yojana%20Guidelines.pdf |
| S015 | Mukhyamantri Vayoshree Yojana | HTML | State | https://sjsa.maharashtra.gov.in/en/scheme/chief-minister-vayoshree-scheme/ |
| S016 | Senior Citizens' Savings Scheme – India Post | HTML | Central | https://www.indiapost.gov.in/banking-services/savings |
| S017 | Senior Citizens' Savings Scheme Rules, 2019 (downloaded by hand) | PDF | Central | https://www.nsiindia.gov.in/writereaddata/SchemeRules/SeniorCitizensSavingsSchemeRule.pdf |
| S018 | Income tax provisions for senior citizens, AY 2026–27 | HTML | Central | https://www.incometax.gov.in/iec/foportal/help/individual/return-applicable-2 |
| S019 | RBI directions on term deposits for senior citizens | HTML | Central | https://www.rbi.org.in/Scripts/NotificationUser.aspx?Id=13157&Mode=0 |
| S020 | Reverse mortgage loans – RBI FAQs | HTML | Central | https://www.rbi.org.in/CommonPerson/english/Scripts/FAQs.aspx?Id=701 |
| S021 | Ayushman Bharat PM-JAY overview (PIB) | HTML | Central | https://www.pib.gov.in/PressReleasePage.aspx?PRID=2313393&lang=1&reg=48 |
| S022 | Ayushman Vay Vandana Card – enrolment process | PDF | Central | https://cdnbbsr.s3waas.gov.in/s3169779d3852b32ce8b1a1724dbf5217d/uploads/2024/11/20241104222942183.pdf |
| S023 | National Programme for Health Care of the Elderly | HTML | Central | https://www.dghs.mohfw.gov.in/national-programme-for-the-health-care-of-the-elderly.php |
| S025 | Standard Treatment Guidelines for Dementia | PDF | Central | https://www.clinicalestablishments.mohfw.gov.in/sites/default/files/standard-treatment-guidelines/606.pdf |
| S026 | AVYAY – scheme overview | HTML | Central | https://www.dosje.gov.in/schemes-and-services/atal-vayo-abhyuday-yojana-avyay/ |
| S027 | Integrated Programme for Senior Citizens (IPSrC) | HTML | Central | https://www.dosje.gov.in/schemes-and-services/integrated-programme-for-senior-citizens-ipsrc/ |
| S029 | Maharashtra State Policy for Senior Citizens, 2013 | PDF | State | https://cdnbbsr.s3waas.gov.in/s3b090409688550f3cc93f4ed88ec6cafb/uploads/2025/01/202501061471716819.pdf |
| S030 | Maharashtra emergency contact numbers | HTML | State | https://rnr.maharashtra.gov.in/en/ |
| S031 | Indian Railways senior citizen concession (withdrawn 2020) | PDF | Central | https://contents.irctc.co.in/en/Senior_Citizen_Concession.pdf |
| S033 | Aadhaar enrolment and update – supporting documents (UIDAI) | PDF | Central | https://backend.uidai.gov.in/get/files/media/document/2026-06/List_of_Supporting_Document_for_Aadhaar_Enrolment_and_Update.pdf |
| S035 | Maharashtra grievance redressal portal (Aaple Sarkar) | HTML | State | https://grievances.maharashtra.gov.in/en |

Notes on specific sources:

- **S006** (14 Oct 2026) says the old-age pension scheme was renamed Pradhan Mantri Vridhavastha Pension Yojana and continues in its existing form. Older pages (S002, S005) still use the old name IGNOAPS. This conflict is deliberate test material for the evaluation set.

## Ingestion design

Pipeline: `loader.py` (read the catalogue) → `downloader.py` (fetch and cache) → `extractor.py` (extract, clean, quality check).

- **Source catalogue in a CSV.** `data/sources.csv` is the single source of truth (ID, URL, type, jurisdiction, notes). Every other file reads it.
- **Cache raw files by source ID** (`data/raw/S001.pdf`). IDs are short, unique and stable; URL-based names are long, can collide and can change. Caching makes re-runs fast, works offline, and lets me save a file by hand when a site blocks scripts.
- **Download checks:** a timeout, a browser-like User-Agent, HTTP status check, a minimum file size (500 bytes) and, for PDFs, a check that the bytes start with `%PDF`. One failure never stops the others.
- **Different extractors for PDF and HTML.** PDFs: `pypdf`, page by page, so citations can carry a page number. It is fine for text-heavy legal prose; I did not need table handling or the licence trade-off of PyMuPDF. HTML: BeautifulSoup, walking the smallest block elements (`p`, `li`, headings, table rows) so sentences stay whole, and headings become section names.
- **Cleaning:** remove running headers and footers by detecting short lines that repeat on many pages (rather than hard-coding "IndiaCode"); remove a page number only if it equals that page's own number (so a line like `112` in a helpline list is never deleted); drop soft hyphens and non-breaking spaces.
- **A quality report, not trust.** "Downloaded" does not mean "has content". `data/extraction_report.csv` records characters extracted per source and flags EMPTY and THIN ones. Latest run: 23 OK, 6 short pages reviewed by hand and accepted `[CONFIRM]`, 0 empty, 0 missing (29 sources).

### What went wrong (and what I learned)

1. **JavaScript-built pages** download fine but contain no text. The extraction report caught this (0 characters from a 42 KB file), which is why the report exists.
2. **My own bug removed whole pages.** I stripped `<form>` tags as noise, but RBI and PIB pages wrap the entire page in one `<form>`. Removing them dropped 30,000–47,000 characters each. Comparing "raw visible text" with "extracted text" exposed it.
3. **Incomplete SSL certificate chains** on some `.gov.in` hosts make Python fail while browsers succeed.
4. **Scanned PDFs** have no text layer; extraction silently returns empty strings, so the report flags them.

### Chunking `[TODO: confirm once the chunker is written]`

Planned: chunk by words (about 200–250 words, small overlap), respecting section boundaries where headings exist, and keep source, title, section and page as metadata on every chunk. Reasoning: a family question usually maps to one section of one document, so cutting at headings keeps a fact together with its label (for example, an amount with the age band it applies to), and the metadata lets every answer cite exactly where it came from.

## Retrieval, answering, evaluation, results

`[TODO]` Embeddings and vector store; answering with citations and an explicit "I don't know from these sources"; hand-written evaluation set (25+ questions, 5+ unanswerable, 5+ in the voice of a stressed family member); retrieval and answer metrics; one experiment comparing two configurations; results table and observations.

## AI tools used

I used AI assistants throughout and want to be specific about what they did. `[EDIT to match what actually happened]`

- **Claude (Anthropic):** explained each step and its trade-offs, reviewed my code, and helped write and debug parts of `downloader.py` and `extractor.py` (including the repeated-header removal and the HTML block-walking). I had a first draft of the HTML extractor and the debugging helpers before the review.
- **ChatGPT:** helped me debug extraction on specific pages (for example the grievance portal's layout).
- I read and ran every piece, tested it on real sources, and made the decisions about which sources to keep or drop.

## What I would do next with more time


- Hybrid search (keyword plus embeddings) and a reranker, since helpline numbers and scheme names are exact-match terms that embeddings can blur.
- A Hinglish and Marathi section in the evaluation set.
- Per-source "last verified" dates surfaced in answers, since pension amounts and scheme names change.
- A small Streamlit or FastAPI front end and latency numbers.

## Time spent

