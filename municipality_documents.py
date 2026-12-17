import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse, unquote

import fitz
import requests

INPUT = Path("diagnostics/municipality_discovery.json")
OUTPUT = Path("diagnostics/municipality_documents.json")
HEADERS = {"User-Agent": "LietavskaLuckaMunicipalityMonitor/0.1 (+public municipal document review)"}
MAX_WORKERS = 8

def safe_name(value):
    value = unquote(value or "document")
    value = re.sub(r"[^A-Za-z0-9._-]+", "_", value).strip("._")
    return (value or "document")[:120]

def filename_from_response(response, url):
    cd = response.headers.get("content-disposition", "")
    match = re.search(r'filename\*?=(?:UTF-8\'\')?"?([^";]+)', cd, re.I)
    if match:
        return safe_name(match.group(1).strip('"'))
    tail = urlparse(url).path.rsplit("/", 1)[-1]
    return safe_name(tail or "document")

def extract_pdf(content):
    doc = fitz.open(stream=content, filetype="pdf")
    pages = []
    for page in doc:
        pages.append(page.get_text("text") or "")
    text = "\n\n".join(pages).strip()
    chars = len(text)
    alnum = sum(ch.isalnum() for ch in text)
    replacement = text.count("\ufffd")
    printable = sum(ch.isprintable() for ch in text)
    nonprintable = sum(1 for ch in text if not ch.isprintable() and not ch.isspace())
    quality = {
        "page_count": len(pages),
        "text_chars": chars,
        "avg_chars_per_page": round(chars / max(1, len(pages)), 1),
        "alphanumeric_ratio": round(alnum / max(1, chars), 3),
        "replacement_char_ratio": round(replacement / max(1, chars), 4),
        "printable_ratio": round(printable / max(1, chars), 3),
        "nonprintable_char_ratio": round(nonprintable / max(1, chars), 4),
    }
    needs_ocr = (
        quality["avg_chars_per_page"] < 35
        or quality["alphanumeric_ratio"] < 0.30
        or quality["replacement_char_ratio"] > 0.01
        or quality["nonprintable_char_ratio"] > 0.001
    )
    doc.close()
    return text, quality, needs_ocr

def process_one(entry):
    url = entry["url"]
    result = {
        "url": url,
        "label": entry.get("text", ""),
        "status": "failed",
        "http_status": None,
        "content_type": None,
        "bytes": None,
        "filename": None,
        "sha256": None,
        "file_type": "unknown",
        "text": "",
        "text_quality": None,
        "needs_ocr": False,
        "error": None,
    }
    try:
        response = requests.get(url, headers=HEADERS, timeout=(20, 90), allow_redirects=True)
        result["http_status"] = response.status_code
        result["content_type"] = response.headers.get("content-type", "").split(";")[0].strip().lower()
        response.raise_for_status()
        content = response.content
        result["bytes"] = len(content)
        result["filename"] = filename_from_response(response, url)
        result["sha256"] = hashlib.sha256(content).hexdigest()

        if content.startswith(b"%PDF-"):
            result["file_type"] = "pdf"
            text, quality, needs_ocr = extract_pdf(content)
            result["text"] = text
            result["text_quality"] = quality
            result["needs_ocr"] = needs_ocr
        elif content.startswith(b"\x89PNG") or content.startswith(b"\xff\xd8"):
            result["file_type"] = "image"
            result["needs_ocr"] = True
        elif content.lstrip().startswith(b"<!DOCTYPE html") or content.lstrip().startswith(b"<html"):
            raise ValueError("Odkaz namiesto dokumentu vrátil HTML stránku.")
        else:
            result["file_type"] = result["content_type"] or "other"
            result["needs_ocr"] = False

        result["status"] = "downloaded"
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result

def main():
    if not INPUT.exists():
        raise SystemExit("Chýba diagnostics/municipality_discovery.json. Najprv spusti zber obecných stránok.")
    discovery = json.loads(INPUT.read_text(encoding="utf-8"))

    unique = {}
    for item in discovery.get("items", []):
        for attachment in item.get("attachments", []):
            url = attachment.get("url")
            if url:
                unique.setdefault(url, {
                    "url": url,
                    "text": attachment.get("text", ""),
                    "source_title": item.get("title") or item.get("list_title"),
                    "source_url": item.get("url"),
                    "section": item.get("section"),
                })

    results = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(process_one, entry): entry for entry in unique.values()}
        for future in as_completed(futures):
            entry = futures[future]
            result = future.result()
            result.update({
                "source_title": entry.get("source_title"),
                "source_url": entry.get("source_url"),
                "section": entry.get("section"),
            })
            results.append(result)

    results.sort(key=lambda x: (x.get("section") or "", x.get("source_title") or "", x["url"]))
    failed = [x for x in results if x["status"] != "downloaded"]
    pdfs = [x for x in results if x["file_type"] == "pdf"]
    report = {
        "schema_version": 1,
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_discovery_checked_at_utc": discovery.get("checked_at_utc"),
        "complete": discovery.get("complete") is True and not failed and len(results) == len(unique),
        "unique_attachments": len(unique),
        "downloaded": len(results) - len(failed),
        "failed": len(failed),
        "pdf_count": len(pdfs),
        "pdfs_needing_ocr": sum(1 for x in pdfs if x["needs_ocr"]),
        "other_images_needing_ocr": sum(1 for x in results if x["file_type"] == "image" and x["needs_ocr"]),
        "errors": [{"url": x["url"], "error": x["error"]} for x in failed],
        "documents": results,
        "note": "Tento krok sťahuje a diagnostikuje prílohy. Pri PDF vyťaží text zo všetkých strán a označí pravdepodobné skeny alebo nekvalitný text na OCR. OCR sa vykoná až v ďalšom kroku.",
    }
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {
        "complete": report["complete"],
        "unique_attachments": report["unique_attachments"],
        "downloaded": report["downloaded"],
        "failed": report["failed"],
        "pdf_count": report["pdf_count"],
        "pdfs_needing_ocr": report["pdfs_needing_ocr"],
        "other_images_needing_ocr": report["other_images_needing_ocr"],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    if not report["complete"]:
        raise SystemExit("Spracovanie príloh nie je úplné. Pozri municipality_documents.json.")

if __name__ == "__main__":
    main()

# Trigger full re-audit after adding the nonprintable-character OCR heuristic.
