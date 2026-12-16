import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse, unquote

import fitz
import pytesseract
import requests
from docx import Document
from PIL import Image

INPUT = Path("diagnostics/municipality_documents.json")
OUTPUT = Path("diagnostics/municipality_ocr.json")
HEADERS = {"User-Agent": "LietavskaLuckaMunicipalityMonitor/0.1"}
MAX_WORKERS = 4
OCR_DPI = 220

def ocr_pdf(content, url):
    pdf = fitz.open(stream=content, filetype="pdf")
    pages = []
    errors = []
    for index, page in enumerate(pdf):
        try:
            pix = page.get_pixmap(dpi=OCR_DPI, alpha=False)
            image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            text = pytesseract.image_to_string(image, lang="slk+eng", config="--psm 3")
            pages.append({
                "page": index + 1,
                "text": text.strip(),
                "chars": len(text.strip()),
            })
        except Exception as exc:
            errors.append({"page": index + 1, "error": f"{type(exc).__name__}: {exc}"})
            pages.append({"page": index + 1, "text": "", "chars": 0})
    pdf.close()
    return pages, errors

def process_one(entry):
    url = entry["url"]
    result = {
        "url": url,
        "filename": entry.get("filename"),
        "source_title": entry.get("source_title"),
        "source_url": entry.get("source_url"),
        "section": entry.get("section"),
        "status": "failed",
        "file_type": entry.get("file_type"),
        "pages": [],
        "full_text": "",
        "error": None,
    }
    try:
        response = requests.get(url, headers=HEADERS, timeout=(20, 120), allow_redirects=True)
        response.raise_for_status()
        content = response.content
        if entry.get("file_type") == "pdf" and content.startswith(b"%PDF-"):
            pages, errors = ocr_pdf(content, url)
            result["pages"] = pages
            result["full_text"] = "\n\n".join(
                f"[STRANA {p['page']}]\n{p['text']}" for p in pages
            )
            result["page_errors"] = errors
            result["status"] = "ocr_completed" if not errors else "ocr_partial"
        elif entry.get("file_type", "").endswith("wordprocessingml.document") or content[:2] == b"PK":
            import io
            document = Document(io.BytesIO(content))
            paragraphs = [p.text.strip() for p in document.paragraphs if p.text.strip()]
            tables = []
            for table in document.tables:
                for row in table.rows:
                    tables.append(" | ".join(cell.text.strip() for cell in row.cells))
            result["full_text"] = "\n".join(paragraphs + tables)
            result["status"] = "text_extracted"
        else:
            raise ValueError("Nepodporovaný typ prílohy pre OCR/textovú extrakciu.")
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    return result

def main():
    if not INPUT.exists():
        raise SystemExit("Chýba municipality_documents.json.")
    source = json.loads(INPUT.read_text(encoding="utf-8"))
    targets = []
    for item in source.get("documents", []):
        if item.get("file_type") == "pdf" and item.get("needs_ocr"):
            targets.append(item)
        elif item.get("file_type", "").endswith("wordprocessingml.document"):
            targets.append(item)

    results = []
    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(process_one, item): item for item in targets}
        for future in as_completed(futures):
            results.append(future.result())
    results.sort(key=lambda x: (x.get("section") or "", x.get("source_title") or "", x["url"]))

    failed = [x for x in results if x["status"] == "failed"]
    partial = [x for x in results if x["status"] == "ocr_partial"]
    report = {
        "schema_version": 1,
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_documents_checked_at_utc": source.get("checked_at_utc"),
        "complete": not failed and not partial and len(results) == len(targets),
        "targets": len(targets),
        "ocr_pdf_targets": sum(1 for x in targets if x.get("file_type") == "pdf"),
        "docx_targets": sum(1 for x in targets if x.get("file_type", "").endswith("wordprocessingml.document")),
        "completed": sum(1 for x in results if x["status"] in ("ocr_completed", "text_extracted")),
        "failed": len(failed),
        "partial": len(partial),
        "ocr_pages": sum(len(x.get("pages", [])) for x in results),
        "ocr_pages_with_text": sum(1 for x in results for p in x.get("pages", []) if p.get("text")),
        "errors": [{"url": x["url"], "error": x.get("error"), "page_errors": x.get("page_errors", [])} for x in results if x.get("error") or x.get("page_errors")],
        "documents": results,
        "note": "OCR sa vykonáva len na PDF označených v predchádzajúcom kroku. Každá strana zostáva samostatne označená; neúspešné strany sa neskrývajú.",
    }
    OUTPUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("complete","targets","ocr_pdf_targets","docx_targets","completed","failed","partial","ocr_pages","ocr_pages_with_text")}, ensure_ascii=False, indent=2))
    if not report["complete"]:
        raise SystemExit("OCR alebo extrakcia nie je úplná. Pozri municipality_ocr.json.")

if __name__ == "__main__":
    main()
