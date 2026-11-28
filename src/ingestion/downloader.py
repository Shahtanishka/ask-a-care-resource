from pathlib import Path

import requests

from src.ingestion.loader import load_sources

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = PROJECT_ROOT / "data" / "raw"

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; AskACareResource)"}
TIMEOUT_SECONDS = 45
MIN_BYTES = 500


def raw_path(source):
    """Where a source's raw file lives on disk, e.g. data/raw/S001.pdf"""
    extension = "pdf" if source["type"].strip().upper() == "PDF" else "html"
    return RAW_DIR / f"{source['id']}.{extension}"


def already_downloaded(source):
    """True if a usable raw file is already on disk."""
    path = raw_path(source)
    return path.exists() and path.stat().st_size >= MIN_BYTES


def check_pdf(source, content):
    """Raise if a source declared as PDF doesn't start like a PDF."""
    is_pdf = source["type"].strip().upper() == "PDF"
    if is_pdf and not content.startswith(b"%PDF"):
        raise ValueError("not a real PDF (does not start with %PDF)")


def download_source(source):
    """Download one source into data/raw/. Returns 'cached' or 'downloaded'."""
    if already_downloaded(source):
        return "cached"

    response = requests.get(source["url"], headers=HEADERS, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    content = response.content

    if len(content) < MIN_BYTES:
        raise ValueError(f"file too small ({len(content)} bytes)")
    check_pdf(source, content)

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    raw_path(source).write_bytes(content)
    return "downloaded"


def download_all():
    """Download every source. One failure must not stop the others."""
    results = []
    for source in load_sources():
        try:
            status = download_source(source)
            size = raw_path(source).stat().st_size
        except (requests.RequestException, ValueError) as error:
            status, size = f"FAILED: {error}", 0
        results.append({"id": source["id"], "status": status, "bytes": size})
    return results


if __name__ == "__main__":
    results = download_all()
    for r in results:
        print(f"{r['id']:6} {r['bytes']:>9}  {r['status']}")

    failed = [r["id"] for r in results if r["status"].startswith("FAILED")]
    print(f"\n{len(results) - len(failed)}/{len(results)} OK")
    if failed:
        print("Failed:", ", ".join(failed))
        print(f"Save these by hand into {RAW_DIR} as <ID>.pdf or <ID>.html and re-run.")