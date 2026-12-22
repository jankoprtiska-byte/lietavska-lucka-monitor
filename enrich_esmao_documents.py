#!/usr/bin/env python3
"""Extract text from newly discovered eSMAO PDF attachments without archiving binaries."""
import hashlib
import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse
from ocr_fallback import extract_pdf_text_with_fallback, extract_image_text

ROOT = Path("data/monitor")
OUT = ROOT / "documents"
MAX_BYTES = 20 * 1024 * 1024
UA = "LietavskaLuckaDocumentMonitor/1.0"


def load(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return default


def slug(value):
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-")[:80] or "document"


def fetch_attachment(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/pdf,image/*,*/*"})
    with urllib.request.urlopen(req, timeout=35) as response:
        content_type = response.headers.get("Content-Type", "")
        body = response.read(MAX_BYTES + 1)
    if len(body) > MAX_BYTES:
        raise ValueError("PDF prekračuje limit 20 MB.")
    if body.startswith(b"%PDF-"):
        return body, content_type, "pdf"
    path = urlparse(url).path.lower()
    image_exts = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp")
    if (content_type or "").lower().startswith("image/") or path.endswith(image_exts):
        return body, content_type, "image"
    raise ValueError(f"Odkaz nevrátil PDF ani podporovaný obrázok (Content-Type: {content_type or 'neznámy'}).")


def extract(body, kind):
    if kind == "image":
        text, method, complete = extract_image_text(body, language="slk+eng")
        return text, 1, method, complete
    text, method, complete, pages = extract_pdf_text_with_fallback(
        body, language="slk+eng", dpi=300
    )
    return text, len(pages), method, complete


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    latest = load(ROOT / "latest.json", {})
    history = load(ROOT / "history.json", [])
    items = []
    for item in (history if isinstance(history, list) else []) + (latest.get("new_items", []) if isinstance(latest, dict) else []):
        if isinstance(item, dict):
            items.append(item)

    unique = {}
    for item in items:
        for index, attachment in enumerate(item.get("attachments") or []):
            if not isinstance(attachment, dict):
                continue
            url = attachment.get("url")
            if not isinstance(url, str) or not url.startswith("https://lietavskalucka.esmao.sk/"):
                continue
            key = hashlib.sha256(url.encode()).hexdigest()[:20]
            unique[key] = (item, attachment, index)

    results, failed = [], 0
    now = datetime.now(timezone.utc).isoformat()
    for key, (item, attachment, index) in unique.items():
        path = OUT / f"{key}.json"
        old = load(path, {})
        if old.get("content_status") == "text_extracted" and isinstance(old.get("text"), str) and old["text"].strip():
            results.append({"id": key, "status": "already_extracted"})
            continue
        label = attachment.get("text") or attachment.get("label") or f"Príloha {index + 1}"
        record = {
            "schema_version": "1.0",
            "source": "esmao",
            "parent_title": item.get("title"),
            "parent_url": item.get("url"),
            "title": label,
            "source_url": attachment["url"],
            "published_at": item.get("published_date"),
            "checked_at_utc": now,
            "content_status": "link_only",
            "content_type": None,
            "source_sha256": None,
            "text_sha256": None,
            "page_count": None,
            "text": None,
            "extraction_method": None,
            "notes": [],
        }
        try:
            body, content_type, file_kind = fetch_attachment(attachment["url"])
            text, pages, method, complete = extract(body, file_kind)
            record["content_type"] = content_type or ("application/pdf" if file_kind == "pdf" else "image/unknown")
            record["source_sha256"] = hashlib.sha256(body).hexdigest()
            record["page_count"] = pages
            if text:
                record["text"] = text
                record["text_sha256"] = hashlib.sha256(text.encode("utf-8")).hexdigest()
                record["content_status"] = "text_extracted" if complete else "text_partial"
                record["extraction_method"] = method
                if not complete:
                    record["notes"].append("OCR poskytlo iba čiastočný text; dokument zostáva označený na opakované spracovanie.")
            else:
                record["content_status"] = "extraction_failed"
                record["extraction_method"] = method
                record["notes"].append("Natívna extrakcia ani záložné OCR neposkytli použiteľný text.")
        except Exception as exc:
            record["content_status"] = "extraction_failed"
            record["notes"].append(str(exc)[:300])
        path.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        results.append({"id": key, "title": label, "status": record["content_status"], "pages": record["page_count"], "text_chars": len(record["text"] or ""), "url": attachment["url"]})
        if record["content_status"] != "text_extracted":
            failed += 1

    report = {"checked_at_utc": now, "attachments_seen": len(unique), "results": results, "failed_or_unreadable": failed, "ocr_engine": "tesseract", "ocr_language": "slk+eng", "ocr_policy": "native_text_first_then_tesseract_fallback_for_pdf_and_images"}
    (OUT / "latest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if failed:
        # Keep the workflow green when a source is temporarily inaccessible or a PDF is scanned;
        # the JSON explicitly records the limitation and the source URL for manual review.
        print("WARNING: some attachments need retry/OCR/manual review.")


if __name__ == "__main__":
    main()
