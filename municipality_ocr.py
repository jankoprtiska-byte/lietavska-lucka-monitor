import io
import json
import os
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

import fitz
import numpy as np
import requests
from docx import Document
from rapidocr import EngineType, ModelType, OCRVersion, RapidOCR

INPUT = Path("diagnostics/municipality_documents.json")
OUTPUT = Path("diagnostics/municipality_ocr.json")
CHECKPOINT = Path("diagnostics/municipality_ocr_checkpoint.json")
HEADERS = {"User-Agent": "LietavskaLuckaMunicipalityMonitor/0.1"}
OCR_DPI = 180
MAX_IMAGE_SIDE = 2600
REQUEST_TIMEOUT = (20, 120)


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


def make_engine():
    return RapidOCR(params={
        "Det.engine_type": EngineType.ONNXRUNTIME,
        "Det.lang_type": "sk",
        "Det.model_type": ModelType.SMALL,
        "Det.ocr_version": OCRVersion.PPOCRV6,
        "Rec.engine_type": EngineType.ONNXRUNTIME,
        "Rec.lang_type": "sk",
        "Rec.model_type": ModelType.SMALL,
        "Rec.ocr_version": OCRVersion.PPOCRV6,
    })


def extract_page(engine, page, page_number):
    started = time.time()
    pix = page.get_pixmap(dpi=OCR_DPI, colorspace=fitz.csRGB, alpha=False)
    image = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
    height, width = image.shape[:2]
    scale = min(1.0, MAX_IMAGE_SIDE / max(height, width))
    if scale < 1.0:
        new_width = max(1, int(width * scale))
        new_height = max(1, int(height * scale))
        # Pillow is already installed as a RapidOCR dependency in the workflow.
        from PIL import Image
        image = np.asarray(Image.fromarray(image).resize((new_width, new_height), Image.Resampling.LANCZOS))

    result = engine(image)
    lines = []
    if result is not None and getattr(result, "txts", None):
        boxes = getattr(result, "boxes", None)
        scores = getattr(result, "scores", None)
        for i, raw_text in enumerate(result.txts):
            if not raw_text or not raw_text.strip():
                continue
            box = boxes[i] if boxes is not None and len(boxes) > i else None
            y = float(np.mean(box[:, 1])) if box is not None else float(i)
            x = float(np.mean(box[:, 0])) if box is not None else 0.0
            score = float(scores[i]) if scores is not None and len(scores) > i else None
            lines.append({"x": round(x, 1), "y": round(y, 1), "text": raw_text.strip(), "confidence": score})

    # Order lines top-to-bottom, then left-to-right. Nearby lines are grouped by row.
    lines.sort(key=lambda line: (round(line["y"] / 12), line["x"]))
    text = "\\n".join(line["text"] for line in lines)
    confidences = [line["confidence"] for line in lines if line["confidence"] is not None]
    return {
        "page": page_number,
        "text": text,
        "chars": len(text),
        "lines": len(lines),
        "mean_confidence": round(sum(confidences) / len(confidences), 4) if confidences else None,
        "elapsed_seconds": round(time.time() - started, 2),
        "image_size": [int(image.shape[1]), int(image.shape[0])],
        "status": "text_found" if text else "no_text_detected",
        "lines_detail": lines,
    }


def extract_docx(content):
    document = Document(io.BytesIO(content))
    parts = [p.text.strip() for p in document.paragraphs if p.text.strip()]
    for table in document.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text.strip() for cell in row.cells))
    return "\\n".join(parts)


def process_one(entry, engine):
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
    started = time.time()
    try:
        response = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT, allow_redirects=True)
        response.raise_for_status()
        content = response.content

        if entry.get("file_type") == "pdf" and content.startswith(b"%PDF-"):
            pdf = fitz.open(stream=content, filetype="pdf")
            try:
                for index, page in enumerate(pdf):
                    try:
                        page_result = extract_page(engine, page, index + 1)
                        result["pages"].append(page_result)
                        print(
                            f"  strana {index + 1}/{len(pdf)}: {page_result['lines']} riadkov, "
                            f"{page_result['chars']} znakov, {page_result['elapsed_seconds']} s",
                            flush=True,
                        )
                    except Exception as exc:
                        result["pages"].append({
                            "page": index + 1, "text": "", "chars": 0, "lines": 0,
                            "status": "error", "error": f"{type(exc).__name__}: {exc}",
                        })
            finally:
                pdf.close()

            page_errors = [p for p in result["pages"] if p.get("status") == "error"]
            result["full_text"] = "\\n\\n".join(
                f"[STRANA {p['page']}]\\n{p.get('text', '')}" for p in result["pages"]
            )
            result["page_count"] = len(result["pages"])
            result["pages_with_text"] = sum(1 for p in result["pages"] if p.get("chars", 0) > 0)
            result["total_chars"] = len(result["full_text"])
            result["mean_confidence"] = (
                round(
                    sum(p["mean_confidence"] for p in result["pages"] if p.get("mean_confidence") is not None)
                    / sum(1 for p in result["pages"] if p.get("mean_confidence") is not None),
                    4,
                )
                if any(p.get("mean_confidence") is not None for p in result["pages"]) else None
            )
            result["page_errors"] = [
                {"page": p["page"], "error": p.get("error")} for p in page_errors
            ]
            result["review_required"] = bool(page_errors) or result["pages_with_text"] < result["page_count"]
            result["status"] = "ocr_partial" if page_errors else "ocr_completed"

        elif entry.get("file_type", "").endswith("wordprocessingml.document") or content[:2] == b"PK":
            result["full_text"] = extract_docx(content)
            result["total_chars"] = len(result["full_text"])
            result["status"] = "text_extracted"
            result["review_required"] = not bool(result["full_text"])
        else:
            raise ValueError("Nepodporovaný typ prílohy pre OCR/textovú extrakciu.")

    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"

    result["elapsed_seconds"] = round(time.time() - started, 2)
    return result


def build_report(source, targets, results, in_progress=False):
    failed = [item for item in results if item["status"] == "failed"]
    partial = [item for item in results if item["status"] == "ocr_partial"]
    review = [item for item in results if item.get("review_required")]
    page_errors = [
        {"url": item["url"], "filename": item.get("filename"), **page_error}
        for item in results for page_error in item.get("page_errors", [])
    ]
    return {
        "schema_version": 4,
        "engine": "RapidOCR 3.x / PP-OCRv6 small / ONNX Runtime",
        "language": "sk",
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_documents_checked_at_utc": source.get("checked_at_utc"),
        "complete": not in_progress and not failed and not partial and len(results) == len(targets),
        "in_progress": in_progress,
        "targets": len(targets),
        "ocr_pdf_targets": sum(1 for item in targets if item.get("file_type") == "pdf"),
        "docx_targets": sum(1 for item in targets if item.get("file_type", "").endswith("wordprocessingml.document")),
        "completed": sum(1 for item in results if item["status"] in ("ocr_completed", "text_extracted")),
        "failed": len(failed),
        "partial": len(partial),
        "documents_needing_manual_review": len(review),
        "ocr_pages": sum(len(item.get("pages", [])) for item in results),
        "ocr_pages_with_text": sum(1 for item in results for page in item.get("pages", []) if page.get("chars", 0) > 0),
        "ocr_pages_without_text": sum(1 for item in results for page in item.get("pages", []) if page.get("status") == "no_text_detected"),
        "ocr_page_errors": len(page_errors),
        "remaining": max(0, len(targets) - len(results)),
        "errors": [
            {"url": item["url"], "filename": item.get("filename"), "error": item.get("error")}
            for item in results if item.get("error")
        ],
        "page_errors": page_errors,
        "documents": results,
        "settings": {
            "ocr_dpi": OCR_DPI,
            "max_image_side_px": MAX_IMAGE_SIDE,
            "execution": "sequential pages; one shared RapidOCR engine",
            "model": "PP-OCRv6 small",
            "runtime": "ONNX Runtime CPU",
        },
        "note": (
            "Výsledok sa zapisuje priebežne po každom dokumente. Strany bez rozpoznaného textu "
            "sa výslovne označia na manuálnu kontrolu; technický výkres môže mať málo textu aj pri správnom OCR."
        ),
    }


def main():
    if not INPUT.exists():
        raise SystemExit("Chýba municipality_documents.json.")
    source = json.loads(INPUT.read_text(encoding="utf-8"))
    if source.get("complete") is not True:
        raise SystemExit("Audit príloh nie je úplný; OCR sa nespustí, aby sa nevytvoril neúplný výsledok.")

    targets = []
    for item in source.get("documents", []):
        if item.get("file_type") == "pdf" and item.get("needs_ocr"):
            targets.append(item)
        elif item.get("file_type", "").endswith("wordprocessingml.document"):
            targets.append(item)

    results_by_url = {}
    if CHECKPOINT.exists():
        try:
            previous = json.loads(CHECKPOINT.read_text(encoding="utf-8"))
            if previous.get("source_documents_checked_at_utc") == source.get("checked_at_utc") and previous.get("engine", "").startswith("RapidOCR"):
                results_by_url = {
                    item["url"]: item for item in previous.get("documents", [])
                    if item.get("status") in ("ocr_completed", "text_extracted")
                }
                print(f"Obnovenie RapidOCR checkpointu: {len(results_by_url)} dokumentov.", flush=True)
        except Exception as exc:
            print(f"Checkpoint sa nepodarilo načítať, začínam od začiatku: {exc}", flush=True)

    print(
        f"RapidOCR štart: {len(targets)} cieľov; PDF {sum(1 for x in targets if x.get('file_type') == 'pdf')}; "
        f"DOCX {sum(1 for x in targets if x.get('file_type', '').endswith('wordprocessingml.document'))}.",
        flush=True,
    )
    engine = make_engine()
    pending = [item for item in targets if item["url"] not in results_by_url]

    for index, entry in enumerate(pending, start=1):
        print(f"\\n===== DOKUMENT {index}/{len(pending)}: {entry.get('filename') or entry['url']} =====", flush=True)
        result = process_one(entry, engine)
        results_by_url[result["url"]] = result
        results = sorted(results_by_url.values(), key=lambda x: (x.get("section") or "", x.get("source_title") or "", x["url"]))
        report = build_report(source, targets, results, in_progress=True)
        atomic_write_json(CHECKPOINT, report)
        atomic_write_json(OUTPUT, report)
        print(
            f"Priebežný stav: hotových {len(results)}/{len(targets)}, zlyhania {report['failed']}, "
            f"čiastočné {report['partial']}, strany s textom {report['ocr_pages_with_text']}.",
            flush=True,
        )

    results = sorted(results_by_url.values(), key=lambda x: (x.get("section") or "", x.get("source_title") or "", x["url"]))
    report = build_report(source, targets, results, in_progress=False)
    atomic_write_json(OUTPUT, report)
    atomic_write_json(CHECKPOINT, report)
    summary_keys = (
        "complete", "targets", "ocr_pdf_targets", "docx_targets", "completed",
        "failed", "partial", "documents_needing_manual_review", "ocr_pages",
        "ocr_pages_with_text", "ocr_pages_without_text", "ocr_page_errors", "remaining",
    )
    print(json.dumps({key: report[key] for key in summary_keys}, ensure_ascii=False, indent=2), flush=True)
    if not report["complete"]:
        raise SystemExit("OCR alebo extrakcia nie je úplná. Pozri municipality_ocr.json.")


if __name__ == "__main__":
    main()
