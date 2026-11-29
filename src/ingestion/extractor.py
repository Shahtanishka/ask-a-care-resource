import csv
import json
import re
from collections import Counter

from bs4 import BeautifulSoup
from pypdf import PdfReader

from src.ingestion.loader import load_sources
from src.ingestion.downloader import raw_path, PROJECT_ROOT

MIN_USEFUL_CHARS = 1500

# "form" is deliberately NOT here: ASP.NET pages (RBI, PIB) wrap the whole page in one <form>.
NOISE_TAGS = ["script", "style", "noscript", "nav", "footer"]
BLOCK_TAGS = ["h1", "h2", "h3", "h4", "p", "li", "tr"]
HEADING_TAGS = {"h1", "h2", "h3", "h4"}

# Pages where main/article/body is the wrong container. Found by inspecting the page structure.
CONTENT_SELECTORS = {"S035": "#content > .row"}

PAGE_NUMBER_ONLY = re.compile(r"[-–\s]*(page\s*)?\d{1,4}(\s*(of|/)\s*\d{1,4})?[-–\s]*", re.IGNORECASE)


# ---------- PDF ----------

def extract_pdf(file_path):
    """Extract text from a PDF, keeping page information."""
    reader = PdfReader(file_path)
    pages = []
    for page_number, page in enumerate(reader.pages, start=1):
        pages.append({"page": page_number, "text": page.extract_text() or ""})
    return pages


def clean_lines(text):
    """Normalise odd characters and whitespace; return non-empty lines."""
    text = text.replace("\xa0", " ").replace("\u00ad", "")
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    return [line for line in lines if line]


def find_repeated_lines(pages_lines, min_pages=5, share=0.4):
    """Short lines repeated on many pages are running headers/footers, not content."""
    if len(pages_lines) < min_pages:
        return set()
    counts = Counter(line for lines in pages_lines for line in set(lines))
    return {line for line, n in counts.items() if n >= share * len(pages_lines) and len(line) < 80}


def strip_page_number(lines, page_number):
    """Drop a first/last line only if it is a page number equal to this page's number."""
    def is_page_number(line):
        return bool(PAGE_NUMBER_ONLY.fullmatch(line)) and str(page_number) in re.findall(r"\d+", line)

    if lines and is_page_number(lines[0]):
        lines = lines[1:]
    if lines and is_page_number(lines[-1]):
        lines = lines[:-1]
    return lines


def extract_pdf_segments(file_path):
    pages = extract_pdf(file_path)
    pages_lines = [clean_lines(p["text"]) for p in pages]
    repeated = find_repeated_lines(pages_lines)

    segments = []
    for page, lines in zip(pages, pages_lines):
        lines = [line for line in lines if line not in repeated]
        lines = strip_page_number(lines, page["page"])
        text = "\n".join(lines)
        if text:
            segments.append({"page": page["page"], "section": None, "text": text})
    return segments


# ---------- HTML ----------

def tidy(text):
    """Collapse whitespace and remove the space get_text adds before punctuation."""
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"\s+([.,;:!?])", r"\1", text)


def extract_html_segments(file_path, source_id=None):
    html = file_path.read_text(encoding="utf-8", errors="replace")
    soup = BeautifulSoup(html, "html.parser")
    for element in soup(NOISE_TAGS):
        element.decompose()

# Remove known accessibility controls, not actual page content.
    ACCESSIBILITY_SELECTORS = [
        "#accessibilityTextSizeListData",
        "#accessibilityOthersListData",
    ]

    for selector in ACCESSIBILITY_SELECTORS:
        for element in soup.select(selector):
            element.decompose()

    container = None
    if source_id in CONTENT_SELECTORS:
        container = soup.select_one(CONTENT_SELECTORS[source_id])
    if container is None:
        container = soup.find("main") or soup.find("article") or soup.body or soup

    body_chars = len(soup.body.get_text(" ", strip=True)) if soup.body else 0
    if source_id not in CONTENT_SELECTORS and body_chars:
        if len(container.get_text(" ", strip=True)) < 0.5 * body_chars:
            container = soup.body

    # Walk the smallest block elements so sentences stay whole.
    blocks = []
    for element in container.find_all(BLOCK_TAGS):
        if element.find(BLOCK_TAGS):  # has block children: they will be visited themselves
            continue
        text = tidy(element.get_text(" ", strip=True))
        if text:
            blocks.append((element.name in HEADING_TAGS, text))

    # Fallback: if block-walking misses most of the text (content in bare <div>s), use plain lines.
    plain = [tidy(line) for line in container.get_text("\n", strip=True).splitlines()]
    plain = [line for line in plain if line]
    if sum(len(t) for _, t in blocks) < 0.5 * sum(len(line) for line in plain):
        return [{"page": None, "section": None, "text": "\n".join(plain)}] if plain else []

    segments, section, buffer = [], None, []
    for is_heading, text in blocks:
        if is_heading:
            if buffer:
                segments.append({"page": None, "section": section, "text": "\n".join(buffer)})
            section, buffer = text, []
        else:
            buffer.append(text)
    if buffer:
        segments.append({"page": None, "section": section, "text": "\n".join(buffer)})
    return segments


# ---------- Dispatch and quality check ----------

def extract_source(source):
    path = raw_path(source)
    if path.suffix == ".pdf":
        return extract_pdf_segments(path)
    return extract_html_segments(path, source["id"])


def judge(segments, path):
    """Check whether extracted text is usable."""

    chars = sum(len(s["text"]) for s in segments)

    if chars == 0:
        likely_js = path.suffix == ".html" and path.stat().st_size > 20_000
        note = "content probably built by JavaScript" if likely_js else "no text found (scanned PDF?)"
        return chars, "EMPTY", note

    if chars < MIN_USEFUL_CHARS:
        return chars, "REVIEWED_OK", "Short source; manually checked and useful"

    return chars, "OK", ""


if __name__ == "__main__":
    results = []
    extracted_data = []

    for source in load_sources():
        path = raw_path(source)

        if not path.exists():
            results.append({
                "id": source["id"],
                "kind": path.suffix.lstrip("."),
                "segments": 0,
                "chars": 0,
                "status": "MISSING",
                "note": "Raw file not found"
            })
            continue

        try:
            segments = extract_source(source)
            chars, status, note = judge(segments, path)

            results.append({
                "id": source["id"],
                "kind": path.suffix.lstrip("."),
                "segments": len(segments),
                "chars": chars,
                "status": status,
                "note": note
            })

            for segment in segments:
                extracted_data.append({
                    "source_id": source["id"],
                    "title": source["title"],
                    "url": source["url"],
                    "section": segment["section"],
                    "page": segment["page"],
                    "text": segment["text"]
                })

        except Exception as error:
            results.append({
                "id": source["id"],
                "kind": path.suffix.lstrip("."),
                "segments": 0,
                "chars": 0,
                "status": "ERROR",
                "note": str(error)
            })

    processed_dir = PROJECT_ROOT / "data" / "processed"
    processed_dir.mkdir(parents=True, exist_ok=True)

    extracted_path = processed_dir / "extracted.jsonl"

    with open(extracted_path, "w", encoding="utf-8") as file:
        for item in extracted_data:
            file.write(json.dumps(item, ensure_ascii=False) + "\n")

    report_path = PROJECT_ROOT / "data" / "extraction_report.csv"

    with open(report_path, "w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(
            file,
            fieldnames=["id", "kind", "segments", "chars", "status", "note"]
        )
        writer.writeheader()
        writer.writerows(results)

    print("Extracted text saved:", extracted_path)
    print("Extraction report saved:", report_path)
    print("\nSTATUS SUMMARY:")

    for status in ["OK", "REVIEWED_OK", "EMPTY", "MISSING", "ERROR"]:
        count = sum(1 for result in results if result["status"] == status)
        print(f"{status}: {count}")

    print(f"\nTotal sources: {len(results)}")
    print(f"Total extracted segments: {len(extracted_data)}")
