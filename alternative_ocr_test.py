import json
import time
from datetime import datetime, timezone
from pathlib import Path

import fitz
import numpy as np
import requests
from rapidocr import EngineType, ModelType, OCRVersion, RapidOCR

URL = "https://lietavskalucka.esmao.sk/download.dat?id=3AF9E6CC556D4A0A91A678140C3F20D5-AB1A869DA12F0385BC313AEA8BBD8C4F"
NAME = "Rozhodnutie.pdf"
OUT = Path("diagnostics/alternative_ocr_test.json")
OUT.parent.mkdir(exist_ok=True)

def main():
    print(f"Sťahujem jediný testovací dokument: {NAME}", flush=True)
    response = requests.get(URL, timeout=(20, 90))
    response.raise_for_status()
    if not response.content.startswith(b"%PDF-"):
        raise RuntimeError("Zdroj nevrátil PDF súbor.")
    pdf = fitz.open(stream=response.content, filetype="pdf")
    print(f"PDF má {len(pdf)} strán.", flush=True)

    print("Inicializujem RapidOCR (PP-OCRv6, slovenčina, ONNX Runtime).", flush=True)
    engine = RapidOCR(params={
        "Det.engine_type": EngineType.ONNXRUNTIME,
        "Det.lang_type": "sk",
        "Det.model_type": ModelType.SMALL,
        "Det.ocr_version": OCRVersion.PPOCRV6,
        "Rec.engine_type": EngineType.ONNXRUNTIME,
        "Rec.lang_type": "sk",
        "Rec.model_type": ModelType.SMALL,
        "Rec.ocr_version": OCRVersion.PPOCRV6,
    })

    pages = []
    for index, page in enumerate(pdf):
        started = time.time()
        pix = page.get_pixmap(dpi=180, colorspace=fitz.csRGB, alpha=False)
        image = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)
        result = engine(image)
        lines = []
        if result is not None and getattr(result, "txts", None):
            boxes = getattr(result, "boxes", None)
            for i, text in enumerate(result.txts):
                if not text or not text.strip():
                    continue
                box = boxes[i] if boxes is not None and len(boxes) > i else None
                y = float(np.mean(box[:, 1])) if box is not None else float(i)
                x = float(np.mean(box[:, 0])) if box is not None else 0.0
                score = float(result.scores[i]) if getattr(result, "scores", None) and len(result.scores) > i else None
                lines.append({"x": x, "y": y, "text": text.strip(), "confidence": score})
        lines.sort(key=lambda item: (round(item["y"] / 12), item["x"]))
        page_text = "\n".join(item["text"] for item in lines)
        pages.append({
            "page": index + 1,
            "chars": len(page_text),
            "lines": len(lines),
            "elapsed_seconds": round(time.time() - started, 2),
            "text": page_text,
            "lines_detail": lines,
        })
        print(f"Strana {index + 1}/{len(pdf)}: {len(lines)} riadkov, {len(page_text)} znakov, {pages[-1]['elapsed_seconds']} s", flush=True)

    full_text = "\n\n".join(f"--- STRANA {p['page']} ---\n{p['text']}" for p in pages)
    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "engine": "RapidOCR 3.x / PP-OCRv6 small / ONNX Runtime",
        "language": "sk",
        "source_filename": NAME,
        "source_url": URL,
        "pdf_pages": len(pdf),
        "pages_with_text": sum(1 for p in pages if p["chars"] > 0),
        "total_chars": len(full_text),
        "pages": pages,
        "full_text": full_text,
    }
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print("\n===== VÝSLEDOK OCR =====", flush=True)
    print(full_text[:12000], flush=True)
    print("\n" + json.dumps({
        "pages": report["pdf_pages"],
        "pages_with_text": report["pages_with_text"],
        "total_chars": report["total_chars"],
    }, ensure_ascii=False), flush=True)
    pdf.close()

if __name__ == "__main__":
    main()
