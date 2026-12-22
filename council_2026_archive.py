#!/usr/bin/env python3
"""Download and extract every published 2026 council PDF from the verified manifest."""
import base64, hashlib, json, os, re, sys, time, zipfile
from pathlib import Path
import requests
import fitz
from rapidocr import EngineType, ModelType, OCRVersion, RapidOCR
import numpy as np
from ocr_fallback import is_usable_text, ocr_image_bytes

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "data/council_2026_seed.json"
OUT = ROOT / "data/council_2026_text.json"
REPORT = ROOT / "diagnostics/council_2026_extraction_report.json"
REPO = os.environ.get("GITHUB_REPOSITORY", "jankoprtiska-byte/lietavska-lucka-monitor")
TOKEN = os.environ.get("GITHUB_TOKEN")
BRANCH = os.environ.get("GITHUB_REF_NAME", "main")
API = "https://api.github.com"
HEADERS = {"User-Agent": "Lietavska-Lucka-Council-Archive/1.0", "Accept": "application/vnd.github+json"}
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"

session = requests.Session()
session.headers.update({"User-Agent": HEADERS["User-Agent"], "Accept": "application/pdf,*/*"})
ocr = None

def get_ocr():
    global ocr
    if ocr is None:
        ocr = RapidOCR(params={
        "Det.engine_type": EngineType.ONNXRUNTIME,
        "Det.lang_type": "sk",
        "Det.model_type": ModelType.SMALL,
        "Det.ocr_version": OCRVersion.PPOCRV6,
        "Rec.engine_type": EngineType.ONNXRUNTIME,
        "Rec.lang_type": "sk",
        "Rec.model_type": ModelType.SMALL,
        "Rec.ocr_version": OCRVersion.PPOCRV6,
    })
    return ocr

def ocr_page(page):
    pix = page.get_pixmap(matrix=fitz.Matrix(300 / 72, 300 / 72), alpha=False)
    image_bytes = pix.tobytes("png")
    from PIL import Image
    import io
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    rapid_text = None
    rapid_error = None
    try:
        result = get_ocr()(img)
        lines = [str(x).strip() for x in (result.txts or []) if str(x).strip()] if result else []
        rapid_text = "\n".join(lines).strip() or None
    except Exception as exc:
        rapid_error = str(exc)[:180]
    if is_usable_text(rapid_text):
        return rapid_text, "rapidocr_ppocrv6_sk"
    # Tesseract is the independent fallback when RapidOCR errors or yields poor text.
    tesseract_text = ocr_image_bytes(image_bytes, language="slk+eng", timeout=150)
    if is_usable_text(tesseract_text):
        return tesseract_text, "tesseract_fallback"
    best = max((rapid_text or "", tesseract_text or ""), key=len).strip()
    if best:
        detail = "rapidocr_and_tesseract_partial"
        if rapid_error:
            detail += ":" + rapid_error
        return best, detail
    return "", "rapidocr_and_tesseract_failed"

def github_put(path, content, message):
    if not TOKEN:
        raise RuntimeError("GITHUB_TOKEN is missing; cannot commit extracted archive.")
    url = f"{API}/repos/{REPO}/contents/{path}"
    r = requests.get(url, headers=HEADERS, params={"ref": BRANCH}, timeout=30)
    sha = r.json().get("sha") if r.status_code == 200 else None
    if r.status_code not in (200, 404):
        raise RuntimeError(f"GitHub read failed for {path}: {r.status_code} {r.text[:500]}")
    payload = {"message": message, "content": base64.b64encode(content.encode("utf-8")).decode("ascii"), "branch": BRANCH}
    if sha:
        payload["sha"] = sha
    w = requests.put(url, headers=HEADERS, json=payload, timeout=60)
    if w.status_code not in (200, 201):
        raise RuntimeError(f"GitHub write failed for {path}: {w.status_code} {w.text[:1000]}")
    return w.json().get("commit", {}).get("sha")

def main():
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    zip_path = ROOT / data.get("pdf_binary_archive_path", "data/council_2026_pdfs_2026.zip")
    pdf_zip = zipfile.ZipFile(zip_path) if zip_path.is_file() else None
    zip_members = set(pdf_zip.namelist()) if pdf_zip else set()
    docs = []
    errors = []
    expected = 0
    for meeting in data["meetings"]:
        for item in meeting["items"]:
            url = item.get("url")
            if not url:
                errors.append({"date": meeting["date"], "type": item["type"], "error": "missing_verified_url"})
                continue
            expected += 1
            key = (meeting["date"], item["type"])
            local_pdf = ROOT / "data/council_2026_pdfs" / meeting["date"] / item.get("filename", "")
            zip_member = f"{meeting['date']}/{item.get('filename', '')}"
            print(f"LOAD {meeting['date']} {item['type']} {zip_member if zip_member in zip_members else (local_pdf if local_pdf.is_file() else url)}", flush=True)
            try:
                if local_pdf.is_file():
                    raw = local_pdf.read_bytes()
                    download_source = "git_binary_directory"
                elif pdf_zip and zip_member in zip_members:
                    raw = pdf_zip.read(zip_member)
                    download_source = "git_binary_zip"
                else:
                    resp = session.get(url, timeout=(20, 90))
                    resp.raise_for_status()
                    raw = resp.content
                    download_source = "direct_official_url_fallback"
                if not raw.startswith(b"%PDF-"):
                    raise ValueError(f"not_pdf: source={download_source} bytes={len(raw)}")
                pdf = fitz.open(stream=raw, filetype="pdf")
                pages = []
                for n, page in enumerate(pdf, 1):
                    txt = page.get_text("text").strip()
                    method = "embedded_text"
                    if not is_usable_text(txt):
                        txt, method = ocr_page(page)
                    pages.append({"page": n, "text": txt, "chars": len(txt), "method": method})
                    print(f"  PAGE {n}/{len(pdf)} {method} chars={len(txt)}", flush=True)
                expected_pages = item.get("pages")
                doc = {
                    "meeting_date": meeting["date"], "document_type": item["type"],
                    "title": item.get("title"), "filename": item.get("filename"),
                    "source_item_page": item.get("item_page"), "source_pdf_url": url,
                    "binary_archive_path": item.get("binary_archive_path"),
                    "binary_archive_member": item.get("binary_archive_member"),
                    "content_source": download_source,
                    "published_date": item.get("published_date"),
                    "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
                    "page_count": len(pdf), "expected_page_count": expected_pages,
                    "page_count_matches": expected_pages in (None, len(pdf)),
                    "extraction_status": "text_extracted" if all(is_usable_text(p["text"]) for p in pages) else "partial",
                    "ocr_fallback_engine": "tesseract", "ocr_fallback_language": "slk+eng",
                    "pages": pages,
                }
                docs.append(doc)
                if doc["extraction_status"] != "text_extracted" or not doc["page_count_matches"]:
                    errors.append({"date": meeting["date"], "type": item["type"], "error": "partial_or_page_count_mismatch"})
                time.sleep(0.25)
            except Exception as exc:
                errors.append({"date": meeting["date"], "type": item["type"], "url": url, "error": str(exc)})
                docs.append({"meeting_date": meeting["date"], "document_type": item["type"], "source_pdf_url": url, "extraction_status": "failed", "error": str(exc)})
    complete = len(docs) == expected and not errors and all(d.get("extraction_status") == "text_extracted" and d.get("page_count_matches", False) for d in docs)
    result = {
        "schema_version": 1, "dataset": "lietavska_lucka_council_2026_full_text",
        "checked_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "complete": complete, "expected_documents": expected, "processed_documents": len(docs),
        "documents_with_full_text": sum(d.get("extraction_status") == "text_extracted" for d in docs),
        "documents_failed_or_partial": sum(d.get("extraction_status") != "text_extracted" for d in docs),
        "pages_using_tesseract_fallback": sum(p.get("method") == "tesseract_fallback" for d in docs for p in d.get("pages", [])),
        "total_pages": sum(d.get("page_count", 0) for d in docs),
        "total_characters": sum(sum(p.get("chars", 0) for p in d.get("pages", [])) for d in docs),
        "documents": docs, "errors": errors,
    }
    OUT.parent.mkdir(exist_ok=True)
    REPORT.parent.mkdir(exist_ok=True)
    serialized = json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    OUT.write_text(serialized, encoding="utf-8")
    REPORT.write_text(json.dumps({k:v for k,v in result.items() if k != "documents"}, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(json.dumps({k:v for k,v in result.items() if k not in ("documents",)}, ensure_ascii=False, indent=2), flush=True)
    commit1 = github_put("data/council_2026_text.json", serialized, "Archive full text of 2026 council meeting PDFs")
    if complete:
        data["content_archive_complete"] = True
        data["complete"] = True
        data["status"] = "complete_2026_council_document_archive"
        data["content_archive"] = "data/council_2026_text.json"
        data["content_archive_checked_at_utc"] = result["checked_at_utc"]
        data["limitations"] = [
            "All 8 meeting dates and all 25 published PDF items in the official 2026 archive are mapped and extracted.",
            "The 14.12.2026 meeting page publishes invitation, resolutions and attendance; no separate minutes document is listed.",
            "Future monitoring should compare official archive pages and attachments against this verified 2026 archive."
        ]
        seed_text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        MANIFEST.write_text(seed_text, encoding="utf-8")
        commit2 = github_put("data/council_2026_seed.json", seed_text, "Mark 2026 council document archive complete")
        print(f"ARCHIVE_COMPLETE commits={commit1},{commit2}", flush=True)
    else:
        print(f"ARCHIVE_PARTIAL commit={commit1}; seed manifest remains incomplete", flush=True)
    if not complete:
        sys.exit(2)

if __name__ == "__main__":
    main()

# Archive run trigger: verified 25 published PDF links across all 2026 meetings.

# Trigger archive extraction after workflow activation.

# Retry after fixing pip's shell parsing of the NumPy version constraint.

# Retry after correcting the malformed import line.
