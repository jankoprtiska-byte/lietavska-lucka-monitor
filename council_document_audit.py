#!/usr/bin/env python3
"""Download and audit all linked 2026 municipal council PDFs.

This is a manual diagnostic stage. It never creates or updates a change-detection
baseline. Original PDFs are downloaded only to the runner temp directory;
the artifact contains metadata and extracted page text.
"""
from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import fitz
import requests

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "council_2026_seed.json"
OUT = ROOT / "diagnostics" / "council_2026_document_audit.json"
OUT.parent.mkdir(parents=True, exist_ok=True)
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; LietavskaLuckaArchiveAudit/1.0)",
    "Accept": "application/pdf,application/octet-stream;q=0.9,*/*;q=0.8",
}
TIMEOUT = (20, 90)
MAX_WORKERS = 4


def write_report(report: dict) -> None:
    tmp = OUT.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(OUT)


def audit_one(meeting: dict, item: dict) -> dict:
    url = item.get("url")
    base = {
        "meeting_date": meeting["date"],
        "type": item.get("type"),
        "title": item.get("title"),
        "filename": item.get("filename"),
        "published_date": item.get("published_date"),
        "source_url": url,
        "item_page": item.get("item_page"),
        "status": "pending",
    }
    if not url:
        return {**base, "status": "missing_url", "error": "No direct document URL in seed."}

    last_error = None
    response = None
    for attempt in range(1, 4):
        try:
            response = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
            break
        except requests.RequestException as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            time.sleep(attempt * 2)
    if response is None:
        return {**base, "status": "download_error", "error": last_error}

    body = response.content
    digest = hashlib.sha256(body).hexdigest()
    result = {
        **base,
        "http_status": response.status_code,
        "content_type": response.headers.get("Content-Type"),
        "bytes": len(body),
        "sha256": digest,
        "final_url": response.url,
    }
    if response.status_code != 200:
        return {**result, "status": "http_error", "error": f"HTTP {response.status_code}"}
    if not body.startswith(b"%PDF-"):
        sample = body[:300].decode("utf-8", errors="replace")
        challenge = any(x in sample.lower() for x in ("hcaptcha", "bezpečnostné overenie", "captcha"))
        return {
            **result,
            "status": "blocked_or_not_pdf" if challenge else "not_pdf",
            "error": "Response did not contain a PDF signature.",
            "response_preview": sample,
        }

    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=True) as temp:
            temp.write(body)
            temp.flush()
            pdf = fitz.open(temp.name)
            pages = []
            for index, page in enumerate(pdf):
                text = page.get_text("text", sort=True).strip()
                pages.append({
                    "page": index + 1,
                    "chars": len(text),
                    "text": text,
                })
            full_text = "\n\n".join(p["text"] for p in pages)
            pdf_pages = len(pdf)
            pdf.close()
        return {
            **result,
            "status": "downloaded_and_extracted" if full_text.strip() else "downloaded_no_text",
            "pages": pdf_pages,
            "total_chars": len(full_text),
            "pages_with_text": sum(bool(p["text"]) for p in pages),
            "pages_without_text": sum(not bool(p["text"]) for p in pages),
            "full_text": full_text,
            "page_text": pages,
            "error": None,
        }
    except Exception as exc:
        return {**result, "status": "pdf_parse_error", "error": f"{type(exc).__name__}: {exc}"}


def main() -> None:
    seed = json.loads(DATA.read_text(encoding="utf-8"))
    meetings = seed.get("meetings", [])
    jobs = [(m, i) for m in meetings for i in m.get("items", [])]
    report = {
        "schema_version": 1,
        "dataset": "lietavska_lucka_council_document_audit",
        "year": 2026,
        "source_seed": "data/council_2026_seed.json",
        "started_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "baseline_created": False,
        "complete": False,
        "targets": len(jobs),
        "completed": 0,
        "failed": 0,
        "documents": [],
        "note": "Manual diagnostic only. This report is not a change-detection baseline.",
    }
    write_report(report)
    print(f"Kontrolujem {len(jobs)} dokumentov z archívu zasadnutí 2026.")
    results = [None] * len(jobs)
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        future_map = {pool.submit(audit_one, m, i): n for n, (m, i) in enumerate(jobs)}
        for future in as_completed(future_map):
            index = future_map[future]
            try:
                results[index] = future.result()
            except Exception as exc:
                m, i = jobs[index]
                results[index] = {
                    "meeting_date": m["date"],
                    "type": i.get("type"),
                    "title": i.get("title"),
                    "source_url": i.get("url"),
                    "status": "unexpected_error",
                    "error": f"{type(exc).__name__}: {exc}",
                }
            report["documents"] = [x for x in results if x is not None]
            report["completed"] = len(report["documents"])
            report["failed"] = sum(x["status"] not in ("downloaded_and_extracted", "downloaded_no_text") for x in report["documents"])
            write_report(report)
            item = results[index]
            print(f"[{report['completed']}/{len(jobs)}] {item.get('meeting_date')} {item.get('type')}: {item.get('status')} ({item.get('bytes', 0)} B)")
    report["finished_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    report["complete"] = report["completed"] == report["targets"] and report["failed"] == 0
    report["total_pages"] = sum(x.get("pages", 0) for x in report["documents"])
    report["total_chars"] = sum(x.get("total_chars", 0) for x in report["documents"])
    write_report(report)
    print(json.dumps({k: report[k] for k in ("complete", "targets", "completed", "failed", "total_pages", "total_chars")}, ensure_ascii=False))
    if not report["complete"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
