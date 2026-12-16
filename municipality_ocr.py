import io
import json
import os
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import fitz
import pytesseract
import requests
from docx import Document
from PIL import Image

INPUT = Path("diagnostics/municipality_documents.json")
OUTPUT = Path("diagnostics/municipality_ocr.json")
CHECKPOINT = Path("diagnostics/municipality_ocr_checkpoint.json")
HEADERS = {"User-Agent": "LietavskaLuckaMunicipalityMonitor/0.1"}

# OCR je záťažovo náročný; nižšie DPI výrazne skracuje čas a znižuje pamäť.
MAX_WORKERS = 2
OCR_DPI = 120
MAX_IMAGE_SIDE = 1800
TESSERACT_TIMEOUT_SECONDS = 90
FALLBACK_TIMEOUT_SECONDS = 60


def atomic_write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=path.stem, suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def ocr_pdf(content):
    pdf = fitz.open(stream=content, filetype="pdf")
    pages = []
    errors = []
    try:
        for index, page in enumerate(pdf):
            try:
                # Renderovať priamo v sivej škále a obmedziť rozmery.
                # Niektoré obecné výkresy majú extrémne veľké skenované strany.
                pix = page.get_pixmap(dpi=OCR_DPI, colorspace=fitz.csGRAY, alpha=False)
                image = Image.frombytes("L", [pix.width, pix.height], pix.samples)
                image.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE), Image.Resampling.LANCZOS)

                # Prvý pokus: rýchlejšia segmentácia bežného dokumentu.
                try:
                    text = pytesseract.image_to_string(
                        image,
                        lang="slk+eng",
                        config="--oem 1 --psm 6",
                        timeout=TESSERACT_TIMEOUT_SECONDS,
                    )
                    method = "psm6"
                except RuntimeError:
                    # Záložný režim pre riedky text, formuláre a výkresy.
                    text = pytesseract.image_to_string(
                        image,
                        lang="slk+eng",
                        config="--oem 1 --psm 11",
                        timeout=FALLBACK_TIMEOUT_SECONDS,
                    )
                    method = "psm11_fallback"

                cleaned = text.strip()
                pages.append({
                    "page": index + 1,
                    "text": cleaned,
                    "chars": len(cleaned),
                    "ocr_method": method,
                    "image_size": [image.width, image.height],
                })
            except Exception as exc:
                errors.append({
                    "page": index + 1,
                    "error": f"{type(exc).__name__}: {exc}",
                })
                pages.append({"page": index + 1, "text": "", "chars": 0})
    finally:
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
        response = requests.get(
            url, headers=HEADERS, timeout=(20, 120), allow_redirects=True
        )
        response.raise_for_status()
        content = response.content

        if entry.get("file_type") == "pdf" and content.startswith(b"%PDF-"):
            pages, errors = ocr_pdf(content)
            result["pages"] = pages
            result["full_text"] = "\n\n".join(
                f"[STRANA {page['page']}]\n{page['text']}" for page in pages
            )
            result["page_errors"] = errors
            result["status"] = "ocr_completed" if not errors else "ocr_partial"

        elif (
            entry.get("file_type", "").endswith("wordprocessingml.document")
            or content[:2] == b"PK"
        ):
            document = Document(io.BytesIO(content))
            paragraphs = [
                paragraph.text.strip()
                for paragraph in document.paragraphs
                if paragraph.text.strip()
            ]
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


def build_report(source, targets, results, in_progress=False):
    failed = [item for item in results if item["status"] == "failed"]
    partial = [item for item in results if item["status"] == "ocr_partial"]
    report = {
        "schema_version": 3,
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_documents_checked_at_utc": source.get("checked_at_utc"),
        "complete": (
            not in_progress
            and not failed
            and not partial
            and len(results) == len(targets)
        ),
        "in_progress": in_progress,
        "targets": len(targets),
        "ocr_pdf_targets": sum(1 for item in targets if item.get("file_type") == "pdf"),
        "docx_targets": sum(
            1 for item in targets
            if item.get("file_type", "").endswith("wordprocessingml.document")
        ),
        "completed": sum(
            1 for item in results
            if item["status"] in ("ocr_completed", "text_extracted")
        ),
        "failed": len(failed),
        "partial": len(partial),
        "ocr_pages": sum(len(item.get("pages", [])) for item in results),
        "ocr_pages_with_text": sum(
            1 for item in results for page in item.get("pages", []) if page.get("text")
        ),
        "remaining": max(0, len(targets) - len(results)),
        "errors": [
            {
                "url": item["url"],
                "error": item.get("error"),
                "page_errors": item.get("page_errors", []),
            }
            for item in results if item.get("error") or item.get("page_errors")
        ],
        "documents": results,
        "settings": {
            "ocr_dpi": OCR_DPI,
            "max_image_side_px": MAX_IMAGE_SIDE,
            "max_workers": MAX_WORKERS,
            "tesseract_timeout_seconds_per_page": TESSERACT_TIMEOUT_SECONDS,
            "fallback_timeout_seconds_per_page": FALLBACK_TIMEOUT_SECONDS,
            "ocr_configs": ["--oem 1 --psm 6", "--oem 1 --psm 11 (fallback)"],
        },
        "note": (
            "Výsledok sa zapisuje priebežne po každom dokončenom dokumente. "
            "Nízky počet rozpoznaných znakov na technickom výkrese nemusí znamenať chybu OCR; "
            "také strany treba vecne skontrolovať."
        ),
    }
    return report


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

    # Pri opakovanom spustení v tom istom jobe zachová už dokončené záznamy.
    results_by_url = {}
    if CHECKPOINT.exists():
        try:
            previous = json.loads(CHECKPOINT.read_text(encoding="utf-8"))
            if previous.get("source_documents_checked_at_utc") == source.get("checked_at_utc"):
                results_by_url = {
                    item["url"]: item
                    for item in previous.get("documents", [])
                    if item.get("status") in ("ocr_completed", "text_extracted")
                }
                print(
                    f"Obnovenie checkpointu: {len(results_by_url)} dokumentov už hotových.",
                    flush=True,
                )
        except Exception as exc:
            print(f"Checkpoint sa nepodarilo načítať, začínam od začiatku: {exc}", flush=True)

    pending = [item for item in targets if item["url"] not in results_by_url]
    print(
        f"OCR štart: {len(targets)} dokumentov, hotových {len(results_by_url)}, "
        f"zostáva {len(pending)}; rozlíšenie {OCR_DPI} DPI.",
        flush=True,
    )

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        futures = {pool.submit(process_one, item): item for item in pending}
        for future in as_completed(futures):
            result = future.result()
            results_by_url[result["url"]] = result
            results = sorted(
                results_by_url.values(),
                key=lambda item: (
                    item.get("section") or "",
                    item.get("source_title") or "",
                    item["url"],
                ),
            )
            report = build_report(source, targets, results, in_progress=True)
            atomic_write_json(CHECKPOINT, report)
            atomic_write_json(OUTPUT, report)
            print(
                f"Priebežný stav: {report['completed']}/{len(targets)} dokončených, "
                f"chyby {report['failed']}, čiastočné {report['partial']}, "
                f"strán s textom {report['ocr_pages_with_text']}. "
                f"Dokument: {result.get('filename') or result['url']}",
                flush=True,
            )

    results = sorted(
        results_by_url.values(),
        key=lambda item: (
            item.get("section") or "",
            item.get("source_title") or "",
            item["url"],
        ),
    )
    report = build_report(source, targets, results, in_progress=False)
    atomic_write_json(OUTPUT, report)
    atomic_write_json(CHECKPOINT, report)

    print(
        json.dumps(
            {key: report[key] for key in (
                "complete", "targets", "ocr_pdf_targets", "docx_targets",
                "completed", "failed", "partial", "ocr_pages",
                "ocr_pages_with_text", "remaining",
            )},
            ensure_ascii=False,
            indent=2,
        ),
        flush=True,
    )

    if not report["complete"]:
        raise SystemExit("OCR alebo extrakcia nie je úplná. Pozri municipality_ocr.json.")


if __name__ == "__main__":
    main()
